#!/usr/bin/env python3
"""CLI for ProofForge Stage 4 evaluation infrastructure (validate, plan, grade)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofforge.contracts import EvidenceLedger  # noqa: E402
from proofforge.eval_harness import (  # noqa: E402
    ARMS,
    build_run_plan,
    check_split_isolation,
    grade_response,
    load_json,
    render_markdown_report,
    summarize_runs,
    validate_dataset,
)

EVAL_DIR = ROOT / "evaluation/proof_reading"
SCHEMA_PATH = EVAL_DIR / "item.schema.json"
DEV_PATH = EVAL_DIR / "dev_set.json"
FORMAL_PATH = EVAL_DIR / "formal_16.json"


def _dataset_for_split(split: str) -> Path:
    return DEV_PATH if split == "dev" else FORMAL_PATH


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ProofForge Stage 4 evaluation CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate", help="Validate dev/formal datasets against schema and isolation rules.")

    p_plan = sub.add_parser("plan", help="Emit deterministic 4-arm run manifest.")
    p_plan.add_argument("--split", choices=["dev", "formal"], default="dev")
    p_plan.add_argument("--repeats", type=int, default=2)

    p_grade = sub.add_parser("grade", help="Grade a JSONL file of structured run responses.")
    p_grade.add_argument("--split", choices=["dev", "formal"], required=True)
    p_grade.add_argument("--responses", type=Path, required=True, help="JSONL responses file.")
    p_grade.add_argument("--ledger", type=Path, default=None, help="Optional session ledger JSONL.")
    p_grade.add_argument("--repeats", type=int, default=1, help="Expected repeats per item per arm.")
    p_grade.add_argument("--markdown", action="store_true", help="Print Markdown table instead of JSON.")

    args = parser.parse_args(argv)

    if args.command == "validate":
        dev_res = validate_dataset(DEV_PATH, SCHEMA_PATH)
        formal_res = validate_dataset(FORMAL_PATH, SCHEMA_PATH)
        iso_res = check_split_isolation(DEV_PATH, FORMAL_PATH)
        report = {
            "ok": dev_res["ok"] and formal_res["ok"] and iso_res["ok"],
            "dev": dev_res,
            "formal": formal_res,
            "isolation": iso_res,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if args.command == "plan":
        ds = load_json(_dataset_for_split(args.split))
        plan = build_run_plan(ds, arms=ARMS, repeats=args.repeats)
        out = {
            "split": args.split,
            "arms": list(ARMS),
            "item_count": len(ds["items"]),
            "repeats": args.repeats,
            "total_planned_runs": len(plan),
            "runs": plan,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    ds = load_json(_dataset_for_split(args.split))
    items_by_id = {it["id"]: it for it in ds["items"]}
    ledger = EvidenceLedger(args.ledger) if args.ledger is not None else None

    graded = []
    for line in args.responses.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        resp = json.loads(line)
        item = items_by_id.get(resp.get("item_id"))
        if item is None:
            print(json.dumps({"ok": False, "error": f"Unknown item_id: {resp.get('item_id')}"}))
            return 1
        graded.append(grade_response(item, resp, ledger=ledger))

    summary = summarize_runs(ds["items"], graded, expected_repeats=args.repeats)
    if args.markdown:
        print(render_markdown_report(summary))
    else:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
