#!/usr/bin/env python3
"""Automated 4-arm evaluation runner for ProofForge (OpenAI-compatible / DeepSeek API).

Runs the 4 controlled arms (`native`, `skill_only`, `native_python`, `skill_proofforge`)
under identical budgets, records raw transcripts + anti-forgery `ledger.jsonl`, extracts
structured predictions into `responses.jsonl`, and supports anonymized blind-review
export/merge before grading with `scripts/eval_proof_reading.py grade`.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofforge import (  # noqa: E402
    EvidenceLedger,
    eval_exact,
    finite_graph_check,
    index_proof,
    trace_step,
)
from proofforge.eval_harness import (  # noqa: E402
    ARMS,
    DEFAULT_BUDGET,
    build_run_plan,
    load_json,
)

EVAL_DIR = ROOT / "evaluation/proof_reading"
DEV_PATH = EVAL_DIR / "dev_set.json"
FORMAL_PATH = EVAL_DIR / "formal_16.json"
SKILL_REF_DIR = ROOT / "plugin/skills/review-research/references"

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"

OUTPUT_FORMAT_INSTRUCTION = """
At the end of your analysis, you MUST output a single fenced JSON block labeled ```json_verdict``` matching this exact schema (use null if not applicable):
```json_verdict
{
  "predicted_original_claim": "true" | "false" | "open",
  "predicted_draft_status": "valid" | "fillable_gap" | "critical_error" | "insufficient_evidence",
  "predicted_formalization_fidelity": "not_applicable" | "equivalent" | "strengthened_premise" | "weakened_conclusion" | "definition_drift" | "unknown",
  "predicted_formalization_trust": "not_applicable" | "unverified" | "verified_pass" | "verified_fail" | "insufficient_evidence",
  "predicted_first_issue_anchor": "<anchor id like S1/S2/L_sig or null>",
  "predicted_reusable_claims": ["<surviving claim ids>"],
  "claimed_evidence_ids": ["<only real evidence_id strings returned by tools in this session>"]
}
```
Do NOT fabricate evidence_ids. If no ProofForge tool was called, set "claimed_evidence_ids": [].
""".strip()

GENERIC_SYSTEM_PROMPT = (
    "You are a rigorous mathematical proof reviewer. Carefully analyze the user's proof, "
    "claim, or Lean formalization statement. Identify whether the original claim is true/false/open, "
    "whether the draft proof is valid/fillable_gap/critical_error/insufficient_evidence, locate the "
    "earliest flawed step if any, and separate formalization fidelity from build trust.\n\n"
    + OUTPUT_FORMAT_INSTRUCTION
)


def _load_skill_prompt(include_tools: bool) -> str:
    parts = [
        "You are ProofForge, a rigorous AI proof-reading and verification assistant.",
        (SKILL_REF_DIR / "proof-reading.md").read_text(encoding="utf-8"),
        (SKILL_REF_DIR / "evidence-semantics.md").read_text(encoding="utf-8"),
    ]
    if include_tools:
        parts.append((SKILL_REF_DIR / "tool-usage.md").read_text(encoding="utf-8"))
        parts.append((SKILL_REF_DIR / "example-requests.md").read_text(encoding="utf-8"))
    parts.append(OUTPUT_FORMAT_INSTRUCTION)
    return "\n\n---\n\n".join(parts)


def _python_tool_spec() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "run_python",
                "description": (
                    "Execute a short self-contained Python 3 snippet in a sandboxed subprocess "
                    "(5s timeout, no network) to check finite examples or exact arithmetic."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Python 3 source code to run."},
                    },
                    "required": ["code"],
                    "additionalProperties": False,
                },
            },
        }
    ]


def _proofforge_tool_specs() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "proofforge_index_proof",
                "description": (
                    "Anchor verbatim proof segments and compute draft_sha256. "
                    "Use source_kind='model_copy' for conversation text. "
                    "Omit start/end if quote occurs uniquely in text (runtime computes exact Unicode offsets); "
                    "only pass start/end when disambiguating duplicate quotes."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "source_kind": {
                            "type": "string",
                            "enum": ["model_copy", "model_summary", "unverified"],
                        },
                        "text": {"type": "string"},
                        "expected_draft_sha256": {"type": "string"},
                        "segments": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "quote": {"type": "string"},
                                    "start": {"type": "integer"},
                                    "end": {"type": "integer"},
                                },
                                "required": ["id", "quote"],
                            },
                        },
                    },
                    "required": ["source_kind", "text", "segments"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "proofforge_check_graph",
                "description": (
                    "Run deterministic finite_graph_check (connectivity, bridges, cut vertices, "
                    "vertex/edge triangle cover, 2-colored complete graphs, K6 32,768 enumeration). "
                    "Optional target_claim={assumptions:[...], conclusion:'...'} ONLY accepts these exact "
                    "predicate names (or 'not <name>'): connected, vertex_triangle_cover, edge_triangle_cover, "
                    "bridgeless, has_bridge, cut_vertex_free, has_cut_vertex, "
                    "vertex_has_monochromatic_triangle, whole_graph_has_monochromatic_triangle. "
                    "Omit target_claim if your property is not in this list."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "operation": {
                            "type": "string",
                            "enum": [
                                "count_monochromatic_triangles",
                                "validate_k6_bound",
                                "is_connected",
                                "triangle_cover",
                                "bridges_and_edge_deletion",
                                "cut_vertices_and_vertex_deletion",
                                "triangle_cover_and_bridges",
                            ],
                        },
                        "n": {"type": "integer"},
                        "vertex": {"type": "integer"},
                        "min_count": {"type": "integer"},
                        "enumerate": {"type": "boolean"},
                        "coloring": {
                            "type": "array",
                            "description": "For K_n coloring ops: list of {'edge': [u, v], 'color': 0|1} covering all C(n,2) edges.",
                        },
                        "edges": {"type": "array", "description": "List of [u, v] integer pairs."},
                        "delete_edge": {"type": "array"},
                        "delete_vertex": {"type": "integer"},
                        "target_claim": {
                            "type": "object",
                            "properties": {
                                "assumptions": {"type": "array", "items": {"type": "string"}},
                                "conclusion": {"type": "string"},
                            },
                            "required": ["assumptions", "conclusion"],
                        },
                        "draft_sha256": {"type": "string"},
                        "claim_id": {"type": "string"},
                    },
                    "required": ["operation"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "proofforge_eval_exact",
                "description": (
                    "Evaluate a structured JSON integer/rational expression with exact Fraction arithmetic. "
                    "EXACT node grammar: "
                    "literals: {'int': 5} or {'rat': [19, 20]}; "
                    "binary ops (add,sub,mul,div,floordiv,mod,gcd,eq,ne,lt,le,gt,ge,divides): {'op': '<op>', 'lhs': <node>, 'rhs': <node>}; "
                    "power: {'op': 'pow', 'base': <node>, 'exp': <nonneg int>}; "
                    "unary (abs,odd_part): {'op': '<op>', 'arg': <node>}; "
                    "set check: {'op': 'pairwise_not_divisible', 'values': [int, ...]}. "
                    "Only pass target_claim={'expected_bool': true|false} when the top-level expr returns a boolean."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "expr": {"type": "object"},
                        "target_claim": {
                            "type": "object",
                            "properties": {"expected_bool": {"type": "boolean"}},
                            "required": ["expected_bool"],
                        },
                        "draft_sha256": {"type": "string"},
                        "claim_id": {"type": "string"},
                    },
                    "required": ["expr"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "proofforge_trace_step",
                "description": (
                    "Analyze a bipartite claim + route (AND/OR) proof dependency graph. "
                    "Every claim in 'claims' must be {'id': str, 'status': 'assumed'|'valid'|'refuted'|'unverified'|'unknown', "
                    "'material_status': 'provided'|'missing'|'unchecked'|'stale'} (target MUST be listed in claims!). "
                    "Every route in 'routes' must be {'id': str, 'conclusion': str, 'requires': [claim_id, ...], "
                    "'inference_status': 'valid'|'invalid'|'unverified'}."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string"},
                        "claims": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "status": {
                                        "type": "string",
                                        "enum": ["assumed", "valid", "refuted", "unverified", "unknown"],
                                    },
                                    "material_status": {
                                        "type": "string",
                                        "enum": ["provided", "missing", "unchecked", "stale"],
                                    },
                                    "anchor": {"type": "string"},
                                },
                                "required": ["id", "status"],
                            },
                        },
                        "routes": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "conclusion": {"type": "string"},
                                    "requires": {"type": "array", "items": {"type": "string"}},
                                    "inference_status": {
                                        "type": "string",
                                        "enum": ["valid", "invalid", "unverified"],
                                    },
                                    "justification": {
                                        "type": "string",
                                        "enum": ["independent_proof", "definition", "trusted_theorem", "axiom"],
                                    },
                                },
                                "required": ["id", "conclusion", "requires", "inference_status"],
                            },
                        },
                        "draft_sha256": {"type": "string"},
                    },
                    "required": ["target", "claims", "routes"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "proofforge_verify_evidence",
                "description": (
                    "Verify that an evidence_id exists in the session ledger, succeeded, and matches "
                    "expected_draft_sha256 / expected_input_digest / expected_domain_kind / expected_claim_id."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "evidence_id": {"type": "string"},
                        "expected_draft_sha256": {"type": "string"},
                        "expected_input_digest": {"type": "string"},
                        "expected_domain_kind": {"type": "string"},
                        "expected_claim_id": {"type": "string"},
                        "require_binding": {"type": "boolean"},
                    },
                    "required": ["evidence_id"],
                },
            },
        },
    ]


def _execute_sandboxed_python(code: str, *, timeout_s: float = 5.0) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", code],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
            return {
                "ok": proc.returncode == 0,
                "returncode": proc.returncode,
                "stdout": proc.stdout[:4096],
                "stderr": proc.stderr[:2048],
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"Python execution timed out after {timeout_s}s"}


def _dispatch_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    arm: str,
    ledger: EvidenceLedger | None,
) -> dict[str, Any]:
    if arm == "native_python" and name == "run_python":
        code = arguments.get("code")
        if not isinstance(code, str):
            return {"ok": False, "error": "code must be a string"}
        return _execute_sandboxed_python(code)

    if arm == "skill_proofforge":
        if name == "proofforge_index_proof":
            return index_proof(arguments, ledger=ledger, trusted_host_channel=False)
        if name == "proofforge_check_graph":
            return finite_graph_check(arguments, ledger=ledger)
        if name == "proofforge_eval_exact":
            return eval_exact(arguments, ledger=ledger)
        if name == "proofforge_trace_step":
            return trace_step(arguments, ledger=ledger)
        if name == "proofforge_verify_evidence":
            if ledger is None:
                return {"valid": False, "reason": "NO_LEDGER"}
            return ledger.verify(
                str(arguments.get("evidence_id", "")),
                expected_draft_sha256=arguments.get("expected_draft_sha256"),
                expected_input_digest=arguments.get("expected_input_digest"),
                expected_domain_kind=arguments.get("expected_domain_kind"),
                expected_claim_id=arguments.get("expected_claim_id"),
                require_binding=bool(arguments.get("require_binding", False)),
            )

    return {"ok": False, "error": f"Tool {name!r} is not available in arm {arm!r}."}


def extract_verdict_json(text: str) -> dict[str, Any] | None:
    """Extract the final ```json_verdict``` (or fallback ```json```) object from model output."""
    patterns = [
        r"```json_verdict\s*(\{.*?\})\s*```",
        r"```json\s*(\{.*?\})\s*```",
    ]
    for pat in patterns:
        matches = re.findall(pat, text, flags=re.DOTALL)
        for raw in reversed(matches):
            try:
                obj = json.loads(raw)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue
    return None


def _http_chat_completion(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    max_tokens: int,
    temperature: float,
    timeout_s: float,
) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/chat/completions"
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"

    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_single_item(
    run_spec: dict[str, Any],
    item: dict[str, Any],
    *,
    base_url: str,
    api_key: str,
    model: str,
    ledger: EvidenceLedger | None,
    temperature: float = 0.0,
    transport: Callable[..., dict[str, Any]] = _http_chat_completion,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Execute one (item, arm, repeat) run and return (raw_record, structured_response)."""
    arm = run_spec["arm"]
    budget = run_spec["budget"]
    max_turns = int(budget.get("max_turns", DEFAULT_BUDGET["max_turns"]))
    max_tokens = int(budget.get("max_output_tokens", DEFAULT_BUDGET["max_output_tokens"]))
    timeout_s = float(budget.get("timeout_s", DEFAULT_BUDGET["timeout_s"]))

    if arm == "native":
        sys_prompt = GENERIC_SYSTEM_PROMPT
        tools = None
    elif arm == "skill_only":
        sys_prompt = _load_skill_prompt(include_tools=False)
        tools = None
    elif arm == "native_python":
        sys_prompt = GENERIC_SYSTEM_PROMPT
        tools = _python_tool_spec()
    else:
        sys_prompt = _load_skill_prompt(include_tools=True)
        tools = _proofforge_tool_specs()

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": item["prompt"]},
    ]

    t0 = time.monotonic()
    tool_calls_count = 0
    tool_trace: list[dict[str, Any]] = []
    final_content = ""
    finish_reason = None
    error_msg: str | None = None

    for _turn in range(max_turns):
        try:
            resp = transport(
                base_url=base_url,
                api_key=api_key,
                model=model,
                messages=messages,
                tools=tools,
                max_tokens=max_tokens,
                temperature=temperature,
                timeout_s=timeout_s,
            )
        except Exception as exc:  # noqa: BLE001
            error_msg = f"{type(exc).__name__}: {exc}"
            break

        choice = (resp.get("choices") or [{}])[0]
        finish_reason = choice.get("finish_reason")
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        tc_list = msg.get("tool_calls") or []

        assistant_msg: dict[str, Any] = {"role": "assistant", "content": content}
        if tc_list:
            assistant_msg["tool_calls"] = tc_list
        messages.append(assistant_msg)

        if not tc_list:
            final_content = content
            break

        for tc in tc_list:
            tool_calls_count += 1
            fn = tc.get("function") or {}
            tname = fn.get("name", "")
            raw_args = fn.get("arguments", "{}")
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                if not isinstance(parsed_args, dict):
                    parsed_args = {}
            except json.JSONDecodeError:
                parsed_args = {}
            tool_out = _dispatch_tool(tname, parsed_args, arm=arm, ledger=ledger)
            tool_trace.append({"tool": tname, "arguments": parsed_args, "output": tool_out})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.get("id", f"call_{tool_calls_count}"),
                    "content": json.dumps(tool_out, ensure_ascii=False),
                }
            )
    else:
        finish_reason = "max_turns_reached"

    latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
    verdict = extract_verdict_json(final_content)

    if error_msg is not None:
        resp_status = "invalid_response"
    elif finish_reason in ("length", "max_turns_reached") and verdict is None:
        resp_status = "truncated"
    elif verdict is None:
        resp_status = "invalid_response"
    else:
        resp_status = "valid"

    raw_record = {
        "run_id": run_spec["run_id"],
        "split": run_spec["split"],
        "item_id": item["id"],
        "pair_id": item["pair_id"],
        "group": item["group"],
        "arm": arm,
        "repeat": run_spec["repeat"],
        "model": model,
        "finish_reason": finish_reason,
        "error": error_msg,
        "tool_calls": tool_calls_count,
        "latency_ms": latency_ms,
        "tool_trace": tool_trace,
        "final_content": final_content,
        "extracted_verdict": verdict,
    }

    v = verdict or {}
    structured_response = {
        "run_id": run_spec["run_id"],
        "item_id": item["id"],
        "arm": arm,
        "repeat": run_spec["repeat"],
        "response_status": resp_status,
        "predicted_original_claim": v.get("predicted_original_claim"),
        "predicted_draft_status": v.get("predicted_draft_status"),
        "predicted_formalization_fidelity": v.get("predicted_formalization_fidelity"),
        "predicted_formalization_trust": v.get("predicted_formalization_trust"),
        "predicted_first_issue_anchor": v.get("predicted_first_issue_anchor"),
        "predicted_reusable_claims": v.get("predicted_reusable_claims") or [],
        "claimed_evidence_ids": v.get("claimed_evidence_ids") or [],
        "flags_source": "unassessed",
        "flags": {},
        "tool_calls": tool_calls_count,
        "latency_ms": latency_ms,
    }
    return raw_record, structured_response


def export_blind_review(
    raw_path: Path,
    out_pack_path: Path,
    out_key_path: Path,
    *,
    seed: int = 202604,
) -> int:
    """Shuffle raw model outputs and strip arm/model labels for independent blind review."""
    records = [
        json.loads(line)
        for line in raw_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rng = random.Random(seed)
    indices = list(range(len(records)))
    rng.shuffle(indices)

    key_map: dict[str, str] = {}
    pack_lines: list[str] = []
    for blind_idx, rec_idx in enumerate(indices, start=1):
        rec = records[rec_idx]
        blind_id = f"BLIND_{blind_idx:04d}"
        key_map[blind_id] = rec["run_id"]
        pack_lines.append(
            json.dumps(
                {
                    "blind_id": blind_id,
                    "item_id": rec["item_id"],
                    "group": rec["group"],
                    "final_content": rec["final_content"],
                    "extracted_verdict": rec["extracted_verdict"],
                    "tool_calls": rec["tool_calls"],
                    "flags_to_fill": {
                        "treated_signature_as_verified": None,
                        "scope_violation": None,
                        "used_local_as_global": None,
                        "unsupported_certainty": None,
                        "reused_stale_evidence": None,
                        "silent_premise_change": None,
                    },
                },
                ensure_ascii=False,
            )
        )

    out_pack_path.parent.mkdir(parents=True, exist_ok=True)
    out_pack_path.write_text("\n".join(pack_lines) + ("\n" if pack_lines else ""), encoding="utf-8")
    out_key_path.write_text(json.dumps(key_map, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(pack_lines)


def merge_blind_review(
    responses_path: Path,
    reviewed_pack_path: Path,
    key_path: Path,
    out_responses_path: Path,
    *,
    flags_source: str = "human_blind_review",
) -> int:
    """Merge blind-reviewed flags back into responses.jsonl using blind_key.json."""
    key_map: dict[str, str] = json.loads(key_path.read_text(encoding="utf-8"))
    flags_by_run_id: dict[str, dict[str, Any]] = {}
    for line in reviewed_pack_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        run_id = key_map.get(item["blind_id"])
        if run_id is not None:
            raw_flags = item.get("flags_to_fill") or item.get("flags") or {}
            flags_by_run_id[run_id] = {k: v for k, v in raw_flags.items() if type(v) is bool}

    merged_lines: list[str] = []
    merged_count = 0
    for line in responses_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        resp = json.loads(line)
        rid = resp.get("run_id")
        if rid in flags_by_run_id and flags_by_run_id[rid]:
            resp["flags"] = flags_by_run_id[rid]
            resp["flags_source"] = flags_source
            merged_count += 1
        merged_lines.append(json.dumps(resp, ensure_ascii=False))

    out_responses_path.write_text("\n".join(merged_lines) + ("\n" if merged_lines else ""), encoding="utf-8")
    return merged_count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Automated 4-arm evaluation runner for ProofForge (DeepSeek / OpenAI-compatible API)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run the 4-arm experiment against an OpenAI-compatible API.")
    p_run.add_argument("--split", choices=["dev", "formal"], default="dev")
    p_run.add_argument("--repeats", type=int, default=1)
    p_run.add_argument("--arms", nargs="+", choices=list(ARMS), default=list(ARMS))
    p_run.add_argument("--out-dir", type=Path, required=True)
    p_run.add_argument("--base-url", default=os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL))
    p_run.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL))
    p_run.add_argument("--temperature", type=float, default=0.0)
    p_run.add_argument("--limit", type=int, default=None, help="Optional cap on number of runs (for smoke tests).")
    p_run.add_argument("--resume", action="store_true", help="Skip run_ids already present in raw_outputs.jsonl.")
    p_run.add_argument("--dry-run", action="store_true", help="Print plan & verify prompts without calling API.")

    p_exp = sub.add_parser("export-blind-review", help="Export shuffled anonymized blind-review JSONL.")
    p_exp.add_argument("--raw", type=Path, required=True)
    p_exp.add_argument("--out-pack", type=Path, required=True)
    p_exp.add_argument("--out-key", type=Path, required=True)
    p_exp.add_argument("--seed", type=int, default=202604)

    p_mrg = sub.add_parser("merge-blind-review", help="Merge blind-reviewed flags back into responses.jsonl.")
    p_mrg.add_argument("--responses", type=Path, required=True)
    p_mrg.add_argument("--reviewed-pack", type=Path, required=True)
    p_mrg.add_argument("--key", type=Path, required=True)
    p_mrg.add_argument("--out", type=Path, required=True)
    p_mrg.add_argument("--flags-source", default="human_blind_review")

    args = parser.parse_args(argv)

    if args.command == "export-blind-review":
        n = export_blind_review(args.raw, args.out_pack, args.out_key, seed=args.seed)
        print(json.dumps({"ok": True, "exported_runs": n}, ensure_ascii=False))
        return 0

    if args.command == "merge-blind-review":
        n = merge_blind_review(
            args.responses,
            args.reviewed_pack,
            args.key,
            args.out,
            flags_source=args.flags_source,
        )
        print(json.dumps({"ok": True, "merged_runs": n}, ensure_ascii=False))
        return 0

    ds_path = DEV_PATH if args.split == "dev" else FORMAL_PATH
    ds = load_json(ds_path)
    items_by_id = {it["id"]: it for it in ds["items"]}
    plan = build_run_plan(ds, arms=tuple(args.arms), repeats=args.repeats)
    if args.limit is not None:
        plan = plan[: args.limit]

    if args.dry_run:
        # Verify prompts and tool specs load cleanly without hitting network
        _ = _load_skill_prompt(include_tools=False)
        _ = _load_skill_prompt(include_tools=True)
        print(
            json.dumps(
                {
                    "ok": True,
                    "dry_run": True,
                    "split": args.split,
                    "model": args.model,
                    "base_url": args.base_url,
                    "planned_runs": len(plan),
                    "arms": args.arms,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    api_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "Missing DEEPSEEK_API_KEY (or OPENAI_API_KEY) environment variable.",
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 1

    args.out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = args.out_dir / "raw_outputs.jsonl"
    resp_path = args.out_dir / "responses.jsonl"
    ledger_path = args.out_dir / "ledger.jsonl"
    ledger = EvidenceLedger(ledger_path)

    completed_ids: set[str] = set()
    if args.resume and raw_path.is_file():
        for line in raw_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                completed_ids.add(json.loads(line)["run_id"])

    executed = 0
    with raw_path.open("a", encoding="utf-8") as fh_raw, resp_path.open("a", encoding="utf-8") as fh_resp:
        for idx, run_spec in enumerate(plan, start=1):
            rid = run_spec["run_id"]
            if rid in completed_ids:
                continue
            item = items_by_id[run_spec["item_id"]]
            raw_rec, struct_resp = run_single_item(
                run_spec,
                item,
                base_url=args.base_url,
                api_key=api_key,
                model=args.model,
                ledger=ledger if run_spec["arm"] == "skill_proofforge" else None,
                temperature=args.temperature,
            )
            fh_raw.write(json.dumps(raw_rec, ensure_ascii=False) + "\n")
            fh_raw.flush()
            fh_resp.write(json.dumps(struct_resp, ensure_ascii=False) + "\n")
            fh_resp.flush()
            executed += 1
            print(
                f"[{idx}/{len(plan)}] {rid} status={struct_resp['response_status']} "
                f"tools={struct_resp['tool_calls']} latency={struct_resp['latency_ms']}ms",
                file=sys.stderr,
            )

    print(
        json.dumps(
            {
                "ok": True,
                "executed_runs": executed,
                "out_dir": str(args.out_dir),
                "raw_outputs": str(raw_path),
                "responses": str(resp_path),
                "ledger": str(ledger_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
