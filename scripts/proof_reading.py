#!/usr/bin/env python3
"""CLI entrypoint for ProofForge deterministic proof-reading tools."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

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


def _load_json_arg(input_path: str) -> dict:
    if input_path == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(input_path).read_text(encoding="utf-8")
    return json.loads(raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run ProofForge deterministic proof-reading checks."
    )
    parser.add_argument(
        "--ledger",
        type=Path,
        default=None,
        help="Optional JSONL session ledger path for recording/verifying evidence IDs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd_name, help_text in [
        ("index-proof", "Anchor verbatim proof segments and compute draft_sha256."),
        ("check-graph", "Run finite_graph_check on a 2-colored complete graph or simple graph."),
        ("eval-exact", "Evaluate a structured JSON integer/rational expression with budgets."),
        ("trace-step", "Analyze bipartite claim/route dependencies and failure propagation."),
    ]:
        p = sub.add_parser(cmd_name, help=help_text)
        p.add_argument(
            "input",
            help="Path to JSON request file, or '-' to read JSON from stdin.",
        )

    pv = sub.add_parser(
        "verify-evidence",
        help="Verify that an evidence_id exists in the session ledger and matches current draft/input/scope.",
    )
    pv.add_argument("evidence_id", help="Evidence ID to look up in --ledger.")
    pv.add_argument("--draft-sha256", dest="draft_sha256", default=None)
    pv.add_argument("--input-digest", dest="input_digest", default=None)
    pv.add_argument("--domain-kind", dest="domain_kind", default=None)
    pv.add_argument("--claim-id", dest="claim_id", default=None)

    args = parser.parse_args(argv)
    ledger = EvidenceLedger(args.ledger) if args.ledger is not None else None

    if args.command == "verify-evidence":
        if ledger is None:
            out = {
                "valid": False,
                "error_code": "INVALID_INPUT",
                "reason": "LEDGER_REQUIRED",
            }
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 1
        out = ledger.verify(
            args.evidence_id,
            expected_draft_sha256=args.draft_sha256,
            expected_input_digest=args.input_digest,
            expected_domain_kind=args.domain_kind,
            expected_claim_id=args.claim_id,
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["valid"] else 1

    try:
        payload = _load_json_arg(args.input)
    except (OSError, json.JSONDecodeError) as exc:
        out = {
            "execution_status": "rejected",
            "error_code": "INVALID_INPUT",
            "message": str(exc),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 1

    if args.command == "index-proof":
        res = index_proof(payload, ledger=ledger)
    elif args.command == "check-graph":
        res = finite_graph_check(payload, ledger=ledger)
    elif args.command == "eval-exact":
        res = eval_exact(payload, ledger=ledger)
    else:
        res = trace_step(payload, ledger=ledger)

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("execution_status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
