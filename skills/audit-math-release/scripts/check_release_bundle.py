#!/usr/bin/env python3
"""Check AI4Math release bundle completeness."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

REQUIRED = {
    "problem_contract": ["problem-contract.yaml", "problem_contract.yaml"],
    "literature_ledger": ["literature-ledger.yaml", "literature_ledger.yaml"],
    "falsification_report": ["falsification-report.yaml", "falsification_report.yaml"],
    "route_decision": ["route-decision.yaml", "route_decision.yaml"],
    "proof_dag": ["proof-dag.yaml", "proof_dag.yaml"],
    "lemma_certificate": ["lemma-certificate.yaml", "lemma_certificate.yaml"],
    "formalization_map": ["formalization-map.yaml", "formalization_map.yaml"],
    "lean_trace": ["lean-trace.yaml", "lean_trace.yaml"],
    "fidelity_audit": ["fidelity-audit.yaml", "fidelity_audit.yaml"],
    "lean_audit": ["lean-audit.yaml", "lean_trust_audit.yaml"],
    "manuscript": ["manuscript.md", "human_proof.tex", "paper.tex"],
    "license": ["LICENSE", "LICENSE.md"],
    "release_audit": ["release-audit.yaml", "release_audit.yaml"],
}

OPTIONAL = {
    "readme": ["README.md"],
}


def exists_any(root: Path, names: list[str]) -> str | None:
    ancestors = [root, *root.parents]
    places = [root, root / "artifacts", root / "ai4math", *ancestors]
    for name in names:
        for place in places:
            candidate = place / name
            if candidate.exists():
                return str(candidate)
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_dir", type=Path)
    args = parser.parse_args()

    root = args.project_dir.resolve()
    required = {key: exists_any(root, names) for key, names in REQUIRED.items()}
    optional = {key: exists_any(root, names) for key, names in OPTIONAL.items()}
    missing_required = sorted(key for key, path in required.items() if not path)
    missing_optional = sorted(key for key, path in optional.items() if not path)

    critical_missing = [
        key
        for key in missing_required
        if key in {"problem_contract", "proof_dag", "lemma_certificate", "manuscript", "release_audit"}
    ]

    audit_verdicts = {}
    for key in ["fidelity_audit", "lean_audit", "release_audit"]:
        path = required.get(key)
        if path:
            data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
            audit_verdicts[key] = data.get("verdict") if isinstance(data, dict) else None

    verdict = "pass"
    if critical_missing:
        verdict = "fail"
    elif any(value == "fail" for value in audit_verdicts.values()):
        verdict = "fail"
    elif any(value != "pass" for value in audit_verdicts.values()):
        verdict = "conditional"
    elif missing_required:
        verdict = "conditional"

    report = {
        "ok": verdict == "pass",
        "verdict": verdict,
        "present_required": {key: path for key, path in required.items() if path},
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "audit_verdicts": audit_verdicts,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if verdict != "fail" else 1


if __name__ == "__main__":
    raise SystemExit(main())
