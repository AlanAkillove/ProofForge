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
    for name in names:
        for place in (root, root / "artifacts", root / "ai4math"):
            path = place / name
            if path.resolve().is_relative_to(root) and path.is_file():
                return str(path)
    return None


def assess(root: Path, license_file: Path | None = None) -> dict:
    required = {k: exists_any(root, names) for k, names in REQUIRED.items()}
    if license_file and license_file.is_file():
        required["license"] = str(license_file.resolve())
    missing = sorted(k for k, path in required.items() if not path)
    audits = {}
    for key in ("fidelity_audit", "lean_audit", "release_audit"):
        if required[key]:
            try:
                data = yaml.safe_load(Path(required[key]).read_text(encoding="utf-8"))
                verdict = data.get("verdict") if isinstance(data, dict) else None
                audits[key] = verdict if verdict in ("pass", "conditional", "fail") else "invalid"
            except (ValueError, OSError, yaml.YAMLError):
                audits[key] = "invalid"
    critical = {"problem_contract", "proof_dag", "lemma_certificate", "manuscript", "release_audit"}
    failed = bool(critical.intersection(missing) or {"fail", "invalid"}.intersection(audits.values()))
    complete = not missing and all(v == "pass" for v in audits.values())
    # Uploaded verdicts alone cannot establish independent approval.
    return {
        "ok": complete, "scope": "inventory", "release_eligible": False,
        "release_status": "FAIL" if failed else "UNKNOWN",
        "verdict": "fail" if failed else "pass" if complete else "conditional",
        "present_required": {k: v for k, v in required.items() if v},
        "missing_required": missing, "audit_verdicts": audits,
        "missing_optional": [k for k, names in OPTIONAL.items() if not exists_any(root, names)],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--license-file", type=Path)
    parser.add_argument("--inventory", action="store_true", help="Only check bundle completeness")
    args = parser.parse_args()
    report = assess(args.project_dir.resolve(), args.license_file)
    if not args.inventory:
        report.update(scope="release", ok=report["release_eligible"])
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1 if report["release_status"] == "FAIL" else 2


if __name__ == "__main__":
    raise SystemExit(main())
