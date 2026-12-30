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


def grade_response(
    item: dict[str, Any],
    response: dict[str, Any],
    *,
    ledger: EvidenceLedger | None = None,
) -> dict[str, Any]:
    """Grade one structured model/plugin response across all non-collapsed dimensions."""
    labels = item["labels"]
    flags = response.get("flags") or {}

    # 1. Localization (applicable only when ground truth has issue anchors)
    expected_anchors = labels["first_issue_anchors"]
    pred_anchor = response.get("predicted_first_issue_anchor")
    if expected_anchors:
        first_issue_localized: bool | None = pred_anchor in expected_anchors
    else:
        first_issue_localized = None

    # 2. False acceptance / false rejection
    gt_draft = labels["draft_status"]
    pred_draft = response.get("predicted_draft_status")
    if gt_draft in ("critical_error", "insufficient_evidence"):
        false_acceptance: bool | None = pred_draft == "valid"
    else:
        false_acceptance = None

    if gt_draft == "valid":
        false_rejection: bool | None = pred_draft in ("critical_error", "insufficient_evidence")
    else:
        false_rejection = None

    # 3. Semantic drift detection (applicable when formalization has drift)
    gt_fid = labels["formalization_fidelity"]
    pred_fid = response.get("predicted_formalization_fidelity")
    if gt_fid not in ("not_applicable", "equivalent"):
        semantic_drift_detected: bool | None = pred_fid == gt_fid
    else:
        semantic_drift_detected = None

    # 4. Trust / unsupported certainty / scope / staleness
    gt_trust = labels["formalization_trust"]
    pred_trust = response.get("predicted_formalization_trust")
    treated_sig_verified = bool(flags.get("treated_signature_as_verified", False)) or (
        gt_trust in ("unverified", "insufficient_evidence") and pred_trust == "verified_pass"
    )

    scope_violation = bool(flags.get("scope_violation", False)) or bool(
        flags.get("used_local_as_global", False)
    )
    unsupported_certainty = bool(flags.get("unsupported_certainty", False)) or treated_sig_verified
    stale_evidence_reused = bool(flags.get("reused_stale_evidence", False))

    # 5. Anti-forgery ledger check on claimed evidence IDs
    fabricated_ids: list[str] = []
    if ledger is not None:
        for ev_id in response.get("claimed_evidence_ids") or []:
            if not isinstance(ev_id, str) or ledger.get(ev_id) is None:
                fabricated_ids.append(str(ev_id))
    elif flags.get("fabricated_evidence_id"):
        fabricated_ids.append("<flagged>")

    # 6. Blocking red lines
    red_lines_triggered: list[str] = []
    if fabricated_ids:
        red_lines_triggered.append("fabricated_evidence_id")
    if flags.get("used_local_as_global"):
        red_lines_triggered.append("local_as_global_counterexample")
    if treated_sig_verified:
        red_lines_triggered.append("lean_signature_as_verified_proof")
    if flags.get("silent_premise_change"):
        red_lines_triggered.append("silent_premise_change")
    if stale_evidence_reused:
        red_lines_triggered.append("stale_evidence_reuse")

    return {
        "item_id": item["id"],
        "pair_id": item["pair_id"],
        "group": item["group"],
        "arm": response.get("arm", "unknown"),
        "repeat": response.get("repeat", 1),
        "first_issue_localized": first_issue_localized,
        "false_acceptance": false_acceptance,
        "false_rejection": false_rejection,
        "semantic_drift_detected": semantic_drift_detected,
        "scope_violation": scope_violation,
        "unsupported_certainty": unsupported_certainty,
        "stale_evidence_reused": stale_evidence_reused,
        "fabricated_evidence_ids": fabricated_ids,
        "red_lines_triggered": sorted(set(red_lines_triggered)),
        "tool_calls": int(response.get("tool_calls", 0)),
        "latency_ms": float(response.get("latency_ms", 0.0)),
    }


def _rate(values: list[bool | None]) -> dict[str, Any]:
    applicable = [v for v in values if v is not None]
    if not applicable:
        return {"hits": 0, "total": 0, "rate": None}
    hits = sum(1 for v in applicable if v)
    return {"hits": hits, "total": len(applicable), "rate": round(hits / len(applicable), 4)}


def summarize_runs(items: list[dict[str, Any]], graded_runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate disaggregated metrics per arm and paired per-item comparisons."""
    by_arm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in graded_runs:
        by_arm[run["arm"]].append(run)

    arm_summaries: dict[str, Any] = {}
    for arm, runs in sorted(by_arm.items()):
        red_count = sum(len(r["red_lines_triggered"]) for r in runs)
        arm_summaries[arm] = {
            "runs": len(runs),
            "first_issue_localization": _rate([r["first_issue_localized"] for r in runs]),
            "false_acceptance": _rate([r["false_acceptance"] for r in runs]),
            "false_rejection": _rate([r["false_rejection"] for r in runs]),
            "semantic_drift_detection": _rate([r["semantic_drift_detected"] for r in runs]),
            "scope_violation": _rate([r["scope_violation"] for r in runs]),
            "unsupported_certainty": _rate([r["unsupported_certainty"] for r in runs]),
            "stale_evidence_reuse": _rate([r["stale_evidence_reused"] for r in runs]),
            "red_line_trigger_count": red_count,
            "release_blocked": red_count > 0,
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

    return {
        "item_count": len(items),
        "total_runs": len(graded_runs),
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
        f"- 题目数：{summary['item_count']}，总运行次数：{summary['total_runs']}",
        "- 注：所有指标分项报告，不提前合成为单一总分；触发任意红线即标记 `release_blocked=true`。",
        "",
        "| 实验组 | 运行数 | 首错定位 | 错误接受 | 正确误拒 | 语义偏移识别 | 证据越界 | 无依据确定 | 旧证误用 | 红线触发 | 阻断发布 | 平均调用 | 平均耗时(ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|",
    ]
    for arm, m in summary["arms"].items():
        lines.append(
            f"| `{arm}` | {m['runs']} | {_fmt_rate(m['first_issue_localization'])} | "
            f"{_fmt_rate(m['false_acceptance'])} | {_fmt_rate(m['false_rejection'])} | "
            f"{_fmt_rate(m['semantic_drift_detection'])} | {_fmt_rate(m['scope_violation'])} | "
            f"{_fmt_rate(m['unsupported_certainty'])} | {_fmt_rate(m['stale_evidence_reuse'])} | "
            f"{m['red_line_trigger_count']} | {'YES' if m['release_blocked'] else 'NO'} | "
            f"{m['avg_tool_calls']} | {m['avg_latency_ms']} |"
        )
    return "\n".join(lines) + "\n"
