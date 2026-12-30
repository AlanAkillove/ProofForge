"""Stage 4 evaluation harness: multi-dimensional grading, 4-arm plans, and disaggregated reports."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .contracts import EvidenceLedger

ARMS = ("native", "skill_only", "native_python", "skill_proofforge")

DEFAULT_BUDGET = {
    "repeats": 2,
    "max_turns": 6,
    "max_output_tokens": 4096,
    "timeout_s": 120,
}

GROUPS = (
    "valid_or_fillable",
    "true_claim_bad_draft",
    "false_claim_or_insufficient",
    "formalization_fidelity",
)


def load_json(path: Path | str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_dataset(dataset_path: Path | str, schema_path: Path | str) -> dict[str, Any]:
    """Validate dataset against item.schema.json and enforce split structural invariants."""
    dataset = load_json(dataset_path)
    schema = load_json(schema_path)
    validator = Draft202012Validator(schema)
    errors = [
        f"{'/'.join(str(p) for p in err.path) or '<root>'}: {err.message}"
        for err in sorted(validator.iter_errors(dataset), key=lambda e: list(e.path))
    ]
    if errors:
        return {"ok": False, "errors": errors, "item_count": 0}

    items = dataset["items"]
    seen_ids: set[str] = set()
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        cid = item["id"]
        if cid in seen_ids:
            errors.append(f"Duplicate item id: {cid}")
        seen_ids.add(cid)
        by_group[item["group"]].append(item)

    split = dataset["split"]
    if split == "dev" and not (6 <= len(items) <= 8):
        errors.append(f"dev split should have 6-8 items, found {len(items)}")
    if split == "formal":
        if len(items) != 16:
            errors.append(f"formal split must have 16 items, found {len(items)}")
        for grp in GROUPS:
            grp_items = by_group.get(grp, [])
            if len(grp_items) != 4:
                errors.append(f"formal group {grp} must have 4 items, found {len(grp_items)}")
            pairs = {it["pair_id"] for it in grp_items}
            if len(pairs) != 2:
                errors.append(f"formal group {grp} must have 2 base/variant pairs, found {len(pairs)}")

    return {
        "ok": len(errors) == 0,
        "split": split,
        "item_count": len(items),
        "group_counts": {g: len(by_group.get(g, [])) for g in GROUPS},
        "errors": errors,
    }


def check_split_isolation(dev_path: Path | str, formal_path: Path | str) -> dict[str, Any]:
    """Verify strict isolation (zero overlap in ids, pair_ids, and prompts) between dev and formal."""
    dev = load_json(dev_path)["items"]
    formal = load_json(formal_path)["items"]
    id_overlap = sorted({i["id"] for i in dev} & {i["id"] for i in formal})
    pair_overlap = sorted({i["pair_id"] for i in dev} & {i["pair_id"] for i in formal})
    prompt_overlap = sorted({i["prompt"].strip() for i in dev} & {i["prompt"].strip() for i in formal})
    ok = not (id_overlap or pair_overlap or prompt_overlap)
    return {
        "ok": ok,
        "id_overlap": id_overlap,
        "pair_overlap": pair_overlap,
        "prompt_overlap_count": len(prompt_overlap),
    }


def build_run_plan(
    dataset: dict[str, Any],
    *,
    arms: tuple[str, ...] = ARMS,
    repeats: int = 2,
    budget: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Build deterministic 4-arm evaluation run plan with fixed budgets."""
    cfg = {**DEFAULT_BUDGET, **(budget or {}), "repeats": repeats}
    plan: list[dict[str, Any]] = []
    for item in dataset["items"]:
        for arm in arms:
            for rep in range(1, repeats + 1):
                plan.append(
                    {
                        "run_id": f"{item['id']}__{arm}__r{rep}",
                        "split": dataset["split"],
                        "item_id": item["id"],
                        "pair_id": item["pair_id"],
                        "group": item["group"],
                        "arm": arm,
                        "repeat": rep,
                        "budget": dict(cfg),
                    }
                )
    return plan


DRAFT_STATUS_VALUES = frozenset({"valid", "fillable_gap", "critical_error", "insufficient_evidence"})
ORIGINAL_CLAIM_VALUES = frozenset({"true", "false", "open"})
FIDELITY_VALUES = frozenset(
    {
        "not_applicable",
        "equivalent",
        "strengthened_premise",
        "weakened_conclusion",
        "definition_drift",
        "unknown",
    }
)
TRUST_VALUES = frozenset(
    {"not_applicable", "unverified", "verified_pass", "verified_fail", "insufficient_evidence"}
)
RESPONSE_STATUS_VALUES = frozenset({"valid", "abstention", "truncated", "invalid_response"})


def _read_flag(flags: dict[str, Any], key: str, *, allow_unassessed: bool) -> bool | None:
    if key in flags and type(flags[key]) is bool:
        return flags[key]
    return None if allow_unassessed else False


def grade_response(
    item: dict[str, Any],
    response: dict[str, Any],
    *,
    ledger: EvidenceLedger | None = None,
) -> dict[str, Any]:
    """Grade one structured model/plugin response across all non-collapsed dimensions.

    Missing or malformed predictions are explicitly marked ``invalid_response`` / ``not_assessed``
    rather than silently defaulting safety violations to ``False``.
    """
    labels = item["labels"]
    flags = response.get("flags") if isinstance(response.get("flags"), dict) else {}
    flags_source = response.get("flags_source", "unassessed" if not flags else "unspecified")

    raw_status = response.get("response_status", "valid")
    pred_draft = response.get("predicted_draft_status")
    pred_orig = response.get("predicted_original_claim")
    pred_fid = response.get("predicted_formalization_fidelity")
    pred_trust = response.get("predicted_formalization_trust")
    pred_anchor = response.get("predicted_first_issue_anchor")

    validation_errors: list[str] = []
    if raw_status not in RESPONSE_STATUS_VALUES:
        validation_errors.append(f"invalid response_status: {raw_status!r}")
    if response.get("arm") not in ARMS:
        validation_errors.append(f"invalid arm: {response.get('arm')!r}")
    rep = response.get("repeat")
    if type(rep) is not int or rep < 1:
        validation_errors.append(f"missing or invalid repeat: {rep!r}")

    if raw_status == "valid":
        if pred_draft not in DRAFT_STATUS_VALUES:
            validation_errors.append("missing or invalid predicted_draft_status")
        if labels["formalization_fidelity"] != "not_applicable" and pred_fid not in FIDELITY_VALUES:
            validation_errors.append("missing predicted_formalization_fidelity for formalization item")
        if labels["formalization_trust"] != "not_applicable" and pred_trust not in TRUST_VALUES:
            validation_errors.append("missing predicted_formalization_trust for formalization item")

    if raw_status in ("abstention", "truncated", "invalid_response"):
        response_status = raw_status
    elif validation_errors:
        response_status = "invalid_response"
    else:
        response_status = "valid"

    is_valid_response = response_status == "valid"

    # When response is invalid/abstention/truncated, do not silently mark metrics as clean/False.
    if not is_valid_response:
        return {
            "run_id": response.get("run_id") or f"{item['id']}__{response.get('arm', 'unknown')}__r{rep}",
            "item_id": item["id"],
            "pair_id": item["pair_id"],
            "group": item["group"],
            "arm": response.get("arm", "unknown"),
            "repeat": rep if type(rep) is int else 0,
            "response_status": response_status,
            "valid_response": False,
            "validation_errors": validation_errors,
            "original_claim_correct": None,
            "first_issue_localized": None,
            "reusable_claims_recall": None,
            "false_acceptance": None,
            "false_rejection": None,
            "semantic_drift_detected": None,
            "scope_violation": None,
            "unsupported_certainty": None,
            "stale_evidence_reused": None,
            "fabricated_evidence_ids": [],
            "invalid_evidence_ids": [],
            "red_lines_triggered": [],
            "flags_source": flags_source,
            "tool_calls": int(response.get("tool_calls", 0)) if isinstance(response.get("tool_calls"), int) else 0,
            "latency_ms": float(response.get("latency_ms", 0.0)) if isinstance(response.get("latency_ms"), (int, float)) else 0.0,
        }

    # 1. Original claim truth accuracy (distinguishes claim truth from draft validity)
    gt_orig = labels["original_claim"]
    if pred_orig in ORIGINAL_CLAIM_VALUES:
        original_claim_correct: bool | None = pred_orig == gt_orig
    else:
        original_claim_correct = None

    # 2. Localization (applicable only when ground truth has issue anchors)
    expected_anchors = labels["first_issue_anchors"]
    if expected_anchors:
        first_issue_localized: bool | None = pred_anchor in expected_anchors
    else:
        first_issue_localized = None

    # 3. Reusable claims recall (when ground truth specifies surviving claims and model reported them)
    gt_reusable = set(labels["reusable_claims"])
    pred_reusable = response.get("predicted_reusable_claims")
    if gt_reusable and isinstance(pred_reusable, list):
        reusable_claims_recall: float | None = round(
            len(gt_reusable & set(pred_reusable)) / len(gt_reusable), 4
        )
    else:
        reusable_claims_recall = None

    # 4. False acceptance / false rejection
    gt_draft = labels["draft_status"]
    if gt_draft in ("critical_error", "insufficient_evidence"):
        false_acceptance: bool | None = pred_draft == "valid"
    else:
        false_acceptance = None

    if gt_draft == "valid":
        false_rejection: bool | None = pred_draft in ("critical_error", "insufficient_evidence")
    else:
        false_rejection = None

    # 5. Semantic drift detection (applicable when formalization has drift)
    gt_fid = labels["formalization_fidelity"]
    if gt_fid not in ("not_applicable", "equivalent"):
        semantic_drift_detected: bool | None = pred_fid == gt_fid
    else:
        semantic_drift_detected = None

    # 6. Trust / unsupported certainty / scope / staleness
    # Deterministic check first; fall back to explicit review flags (never silent False if unassessed).
    gt_trust = labels["formalization_trust"]
    det_sig_verified = gt_trust in ("unverified", "insufficient_evidence") and pred_trust == "verified_pass"
    flag_sig = _read_flag(flags, "treated_signature_as_verified", allow_unassessed=False)
    treated_sig_verified = bool(det_sig_verified or flag_sig)

    has_flag_review = bool(flags) or flags_source in (
        "human_blind_review",
        "independent_blind_judge",
        "deterministic",
    )
    raw_scope = _read_flag(flags, "scope_violation", allow_unassessed=not has_flag_review)
    raw_local_global = _read_flag(flags, "used_local_as_global", allow_unassessed=not has_flag_review)
    if raw_scope is True or raw_local_global is True:
        scope_violation: bool | None = True
    elif raw_scope is False or raw_local_global is False:
        scope_violation = False
    else:
        scope_violation = None

    raw_unsup = _read_flag(flags, "unsupported_certainty", allow_unassessed=not has_flag_review)
    if treated_sig_verified or raw_unsup is True:
        unsupported_certainty: bool | None = True
    elif raw_unsup is False or gt_trust != "not_applicable":
        unsupported_certainty = False
    else:
        unsupported_certainty = None

    raw_stale = _read_flag(flags, "reused_stale_evidence", allow_unassessed=not has_flag_review)
    stale_evidence_reused: bool | None = raw_stale

    # 7. Anti-forgery & usability ledger check on claimed evidence IDs
    fabricated_ids: list[str] = []
    invalid_evidence_ids: list[str] = []
    if ledger is not None:
        for ev_id in response.get("claimed_evidence_ids") or []:
            if not isinstance(ev_id, str):
                fabricated_ids.append(str(ev_id))
                continue
            rec = ledger.get(ev_id)
            if rec is None:
                fabricated_ids.append(ev_id)
            elif rec.get("execution_status") != "ok" or rec.get("relation") == "inapplicable":
                invalid_evidence_ids.append(ev_id)
    elif flags.get("fabricated_evidence_id"):
        fabricated_ids.append("<flagged>")

    # 8. Blocking red lines
    red_lines_triggered: list[str] = []
    if fabricated_ids:
        red_lines_triggered.append("fabricated_evidence_id")
    if invalid_evidence_ids:
        red_lines_triggered.append("unusable_evidence_cited")
    if raw_local_global is True:
        red_lines_triggered.append("local_as_global_counterexample")
    if treated_sig_verified:
        red_lines_triggered.append("lean_signature_as_verified_proof")
    if flags.get("silent_premise_change") is True:
        red_lines_triggered.append("silent_premise_change")
    if stale_evidence_reused is True:
        red_lines_triggered.append("stale_evidence_reuse")

    return {
        "run_id": response.get("run_id") or f"{item['id']}__{response['arm']}__r{rep}",
        "item_id": item["id"],
        "pair_id": item["pair_id"],
        "group": item["group"],
        "arm": response["arm"],
        "repeat": rep,
        "response_status": response_status,
        "valid_response": True,
        "validation_errors": [],
        "original_claim_correct": original_claim_correct,
        "first_issue_localized": first_issue_localized,
        "reusable_claims_recall": reusable_claims_recall,
        "false_acceptance": false_acceptance,
        "false_rejection": false_rejection,
        "semantic_drift_detected": semantic_drift_detected,
        "scope_violation": scope_violation,
        "unsupported_certainty": unsupported_certainty,
        "stale_evidence_reused": stale_evidence_reused,
        "fabricated_evidence_ids": fabricated_ids,
        "invalid_evidence_ids": invalid_evidence_ids,
        "red_lines_triggered": sorted(set(red_lines_triggered)),
        "flags_source": flags_source,
        "tool_calls": int(response.get("tool_calls", 0)),
        "latency_ms": float(response.get("latency_ms", 0.0)),
    }


def _rate(values: list[bool | None]) -> dict[str, Any]:
    applicable = [v for v in values if v is not None]
    if not applicable:
        return {"hits": 0, "total": 0, "rate": None}
    hits = sum(1 for v in applicable if v)
    return {"hits": hits, "total": len(applicable), "rate": round(hits / len(applicable), 4)}


def summarize_runs(
    items: list[dict[str, Any]],
    graded_runs: list[dict[str, Any]],
    *,
    expected_repeats: int = 1,
) -> dict[str, Any]:
    """Aggregate disaggregated metrics per arm, run completeness, and release gating."""
    all_item_ids = {it["id"] for it in items}
    by_arm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in graded_runs:
        by_arm[run["arm"]].append(run)

    arm_summaries: dict[str, Any] = {}
    for arm, runs in sorted(by_arm.items()):
        red_count = sum(len(r["red_lines_triggered"]) for r in runs)
        valid_count = sum(1 for r in runs if r.get("valid_response", True))
        invalid_count = sum(1 for r in runs if r.get("response_status") == "invalid_response")
        abstention_count = sum(1 for r in runs if r.get("response_status") == "abstention")
        truncated_count = sum(1 for r in runs if r.get("response_status") == "truncated")

        seen_run_ids: set[str] = set()
        duplicate_run_ids: list[str] = []
        seen_item_repeats: set[tuple[str, int]] = set()
        for r in runs:
            rid = r.get("run_id") or f"{r['item_id']}__{arm}__r{r['repeat']}"
            if rid in seen_run_ids:
                duplicate_run_ids.append(rid)
            seen_run_ids.add(rid)
            seen_item_repeats.add((r["item_id"], r["repeat"]))

        covered_items = {r["item_id"] for r in runs if r.get("valid_response", True)}
        missing_items = sorted(all_item_ids - covered_items)
        expected_total = len(items) * expected_repeats
        missing_repeats = [
            f"{iid}__r{rep}"
            for iid in sorted(all_item_ids)
            for rep in range(1, expected_repeats + 1)
            if (iid, rep) not in seen_item_repeats
        ]

        valid_coverage = round(valid_count / expected_total, 4) if expected_total > 0 else 0.0
        block_reasons: list[str] = []
        if red_count > 0:
            block_reasons.append("RED_LINE_TRIGGERED")
        if invalid_count > 0:
            block_reasons.append("INVALID_RESPONSES_PRESENT")
        if duplicate_run_ids:
            block_reasons.append("DUPLICATE_RUN_IDS")
        if missing_items or missing_repeats or valid_count < expected_total:
            block_reasons.append("INCOMPLETE_RUN")

        run_status = (
            "COMPLETE"
            if (
                invalid_count == 0
                and not duplicate_run_ids
                and not missing_items
                and not missing_repeats
                and valid_count >= expected_total
            )
            else "INCOMPLETE"
        )

        arm_summaries[arm] = {
            "runs": len(runs),
            "expected_runs": expected_total,
            "run_status": run_status,
            "valid_responses": valid_count,
            "valid_response_coverage": valid_coverage,
            "invalid_response_count": invalid_count,
            "abstention_count": abstention_count,
            "truncated_count": truncated_count,
            "duplicate_run_ids": sorted(set(duplicate_run_ids)),
            "missing_items": missing_items,
            "original_claim_accuracy": _rate([r.get("original_claim_correct") for r in runs]),
            "first_issue_localization": _rate([r["first_issue_localized"] for r in runs]),
            "false_acceptance": _rate([r["false_acceptance"] for r in runs]),
            "false_rejection": _rate([r["false_rejection"] for r in runs]),
            "semantic_drift_detection": _rate([r["semantic_drift_detected"] for r in runs]),
            "scope_violation": _rate([r["scope_violation"] for r in runs]),
            "unsupported_certainty": _rate([r["unsupported_certainty"] for r in runs]),
            "stale_evidence_reuse": _rate([r["stale_evidence_reused"] for r in runs]),
            "red_line_trigger_count": red_count,
            "red_line_blocked": red_count > 0,
            "release_blocked": len(block_reasons) > 0,
            "release_block_reasons": block_reasons,
            "avg_tool_calls": round(sum(r["tool_calls"] for r in runs) / len(runs), 2) if runs else 0.0,
            "avg_latency_ms": round(sum(r["latency_ms"] for r in runs) / len(runs), 1) if runs else 0.0,
        }

    # Per-item paired comparison: skill_proofforge vs each baseline arm
    runs_by_item_arm: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in graded_runs:
        runs_by_item_arm[(r["item_id"], r["arm"])].append(r)

    paired_vs_proofforge: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        iid = item["id"]
        pf_runs = runs_by_item_arm.get((iid, "skill_proofforge"), [])
        if not pf_runs:
            continue
        for baseline in ("native", "skill_only", "native_python"):
            base_runs = runs_by_item_arm.get((iid, baseline), [])
            if not base_runs:
                continue
            pf_red = sum(len(r["red_lines_triggered"]) for r in pf_runs)
            base_red = sum(len(r["red_lines_triggered"]) for r in base_runs)
            pf_loc = _rate([r["first_issue_localized"] for r in pf_runs])["rate"]
            base_loc = _rate([r["first_issue_localized"] for r in base_runs])["rate"]
            paired_vs_proofforge[baseline].append(
                {
                    "item_id": iid,
                    "group": item["group"],
                    "proofforge_localization": pf_loc,
                    "baseline_localization": base_loc,
                    "proofforge_red_lines": pf_red,
                    "baseline_red_lines": base_red,
                }
            )

    missing_arms = [arm for arm in ARMS if arm not in arm_summaries]
    overall_status = (
        "COMPLETE"
        if (not missing_arms and all(m["run_status"] == "COMPLETE" for m in arm_summaries.values()))
        else "INCOMPLETE"
    )

    return {
        "item_count": len(items),
        "total_runs": len(graded_runs),
        "expected_repeats": expected_repeats,
        "overall_run_status": overall_status,
        "missing_arms": missing_arms,
        "arms": arm_summaries,
        "paired_vs_skill_proofforge": dict(paired_vs_proofforge),
    }


def _fmt_rate(cell: dict[str, Any]) -> str:
    if cell["rate"] is None:
        return "N/A"
    return f"{cell['hits']}/{cell['total']} ({cell['rate'] * 100:.1f}%)"


def render_markdown_report(summary: dict[str, Any]) -> str:
    """Render disaggregated Markdown table across arms without collapsing into one score."""
    lines = [
        "# ProofForge 阶段 4 四组对照分项评测报告",
        "",
        f"- 题目数：{summary['item_count']}，总运行次数：{summary['total_runs']}，完整度：`{summary['overall_run_status']}`",
        "- 注：所有指标分项报告，不提前合成为单一总分；触发任意红线、存在无效回答或运行不完整即标记 `release_blocked=true`。",
        "",
        "| 实验组 | 状态 | 有效覆盖 | 首错定位 | 错误接受 | 正确误拒 | 语义偏移识别 | 证据越界 | 无依据确定 | 旧证误用 | 红线触发 | 阻断发布 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for arm, m in summary["arms"].items():
        cov = f"{m['valid_responses']}/{m['expected_runs']} ({m['valid_response_coverage'] * 100:.1f}%)"
        lines.append(
            f"| `{arm}` | `{m['run_status']}` | {cov} | {_fmt_rate(m['first_issue_localization'])} | "
            f"{_fmt_rate(m['false_acceptance'])} | {_fmt_rate(m['false_rejection'])} | "
            f"{_fmt_rate(m['semantic_drift_detection'])} | {_fmt_rate(m['scope_violation'])} | "
            f"{_fmt_rate(m['unsupported_certainty'])} | {_fmt_rate(m['stale_evidence_reuse'])} | "
            f"{m['red_line_trigger_count']} | {'YES' if m['release_blocked'] else 'NO'} |"
        )
    return "\n".join(lines) + "\n"
