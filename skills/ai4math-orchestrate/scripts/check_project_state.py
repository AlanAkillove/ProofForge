#!/usr/bin/env python3
"""Infer the current AI4Math workflow stage from project artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "audit-math-release/scripts"))
from check_release_bundle import assess, exists_any


ARTIFACTS = {
    "problem_contract": ["problem-contract.yaml", "problem_contract.yaml"],
    "literature_ledger": ["literature-ledger.yaml", "literature_ledger.yaml"],
    "falsification_report": ["falsification-report.yaml", "falsification_report.yaml"],
    "route_portfolio": ["route-portfolio.yaml", "route_portfolio.yaml"],
    "route_decision": ["route-decision.yaml", "route_decision.yaml"],
    "proof_dag": ["proof-dag.yaml", "proof_dag.yaml"],
    "lemma_certificate": ["lemma-certificate.yaml", "lemma_certificate.yaml"],
    "formalization_map": ["formalization-map.yaml", "formalization_map.yaml"],
    "lean_trace": ["lean-trace.yaml", "lean_trace.yaml"],
    "fidelity_audit": ["fidelity-audit.yaml", "fidelity_audit.yaml"],
    "lean_audit": ["lean-audit.yaml", "lean_trust_audit.yaml"],
    "manuscript": ["manuscript.md", "human_proof.tex", "manuscript.tex", "paper.tex"],
    "release_audit": ["release-audit.yaml", "release_audit.yaml"],
}


def inspect_project(project_dir: Path) -> dict:
    root = project_dir.resolve()
    found = {key: exists_any(root, names) for key, names in ARTIFACTS.items()}
    present = {key: path for key, path in found.items() if path}

    review = assess(root)
    blockers = review["blockers"]
    audits = review["audit_verdicts"]

    if not found["problem_contract"]:
        stage, next_skill = "IDEA", "specify-math-problem"
    elif "falsification_report" in blockers:
        stage, next_skill = "BLOCKED", "falsify-math-claim"
    elif "problem_contract" in blockers:
        stage, next_skill = "BLOCKED", "specify-math-problem"
    elif "falsification_report" in review["pending"]:
        stage, next_skill = "REVIEW_REQUIRED", "falsify-math-claim"
    elif not found["literature_ledger"] and not found["proof_dag"]:
        stage = "SPECIFIED"
        next_skill = "map-math-literature"
    elif not found["falsification_report"]:
        stage = "SPECIFIED"
        next_skill = "falsify-math-claim"
    elif not found["route_portfolio"] and not found["proof_dag"]:
        stage = "FALSIFICATION_SCREENED"
        next_skill = "explore-proof-routes"
    elif not found["route_decision"]:
        stage = "ROUTES_EXPLORED"
        next_skill = "select-proof-strategy"
    elif not found["proof_dag"]:
        stage = "ROUTES_SELECTED"
        next_skill = "build-proof-dag"
    elif not found["lemma_certificate"]:
        stage = "BLUEPRINTED"
        next_skill = "prove-proof-node"
    elif "lemma_certificate" in blockers or "lemma_certificate" in review["pending"]:
        stage, next_skill = "REVIEW_REQUIRED", "prove-proof-node"
    elif not found["formalization_map"]:
        stage = "INFORMALLY_CLOSED"
        next_skill = "formalize-math-statement"
    elif not found["fidelity_audit"]:
        stage = "FORMALIZED"
        next_skill = "audit-formalization-fidelity"
    elif "fidelity_audit" in blockers or audits.get("fidelity_audit") != "pass":
        stage, next_skill = "REVIEW_REQUIRED", "audit-formalization-fidelity"
    elif not found["lean_trace"]:
        stage = "FORMALIZED"
        next_skill = "formalize-proof-dag"
    elif not found["lean_audit"]:
        stage = "FORMALIZED"
        next_skill = "audit-lean-project"
    elif "lean_audit" in blockers or audits.get("lean_audit") != "pass":
        stage, next_skill = "REVIEW_REQUIRED", "audit-lean-project"
    elif not found["manuscript"]:
        stage = "AUDITED"
        next_skill = "write-math-manuscript"
    elif not found["release_audit"]:
        stage = "WRITTEN"
        next_skill = "audit-math-release"
    else:
        stage = "RELEASE_CANDIDATE"
        next_skill = None

    if stage == "RELEASE_CANDIDATE" and not review["release_eligible"]:
        stage, next_skill = "REVIEW_REQUIRED", "audit-math-release"
    return {"blockers": blockers, "pending": review["pending"], "audit_verdicts": audits,
            "release_status": review["release_status"], "release_eligible": review["release_eligible"],
            "stage": stage, "next_skill": next_skill, "artifacts": present}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect_project(args.project_dir), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
