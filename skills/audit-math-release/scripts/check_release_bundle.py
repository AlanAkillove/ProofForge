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


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise ValueError("ambiguous mapping keys")
        return result


def matches(root, names):
    for name in names:
        for place in (root, root / "artifacts", root / "ai4math"):
            path = place / name
            if path.resolve().is_relative_to(root) and path.is_file():
                yield str(path)


def exists_any(root: Path, names: list[str]) -> str | None:
    return next(matches(root, names), None)


def read_report(path):
    data = yaml.load(Path(path).read_text(encoding="utf-8"), Loader=UniqueLoader)
    if not isinstance(data, dict):
        raise ValueError("expected mapping")
    return data


def audit_verdict(data, kind):
    checks = data.get("checks")
    if (data.get("artifact_type") != "audit-report" or data.get("audit_kind") != kind
            or not isinstance(checks, list) or not checks):
        return "invalid"
    verdict = data.get("verdict")
    if verdict not in ("pass", "fail", "conditional"):
        return "invalid"
    for check in checks:
        if not isinstance(check, dict) or check.get("result") not in (
                "pass", "fail", "not-run", "not-applicable"):
            return "invalid"
        if check.get("severity") == "critical" and check["result"] == "fail":
            return "fail"
        if check["result"] in ("not-run", "fail") and verdict == "pass":
            verdict = "conditional"
    return verdict


def assess(root: Path, license_file: Path | None = None) -> dict:
    required = {k: exists_any(root, names) for k, names in REQUIRED.items()}
    if license_file and license_file.is_file():
        required["license"] = str(license_file.resolve())
    missing = sorted(k for k, path in required.items() if not path)
    audits = {}
    pending = []
    blockers = [key for key, names in REQUIRED.items() if len(list(matches(root, names))) > 1]
    kinds = {"fidelity_audit": "fidelity", "lean_audit": "lean-trust", "release_audit": "release"}
    project_id = None
    for key in ("problem_contract", "falsification_report", "lemma_certificate", *kinds):
        if not required[key]:
            continue
        try:
            data = read_report(required[key])
            if key == "problem_contract":
                project_id = data.get("project_id")
            if not isinstance(project_id, str) or not project_id or data.get("project_id") != project_id:
                blockers.append(key)
            if key == "lemma_certificate":
                if data.get("artifact_type") != "lemma-certificate" or data.get("outcome") == "rejected":
                    blockers.append(key)
                elif data.get("status") == "draft" or data.get("outcome") != "proved":
                    pending.append(key)
            elif key in kinds:
                audits[key] = audit_verdict(data, kinds[key])
                if audits[key] in ("fail", "invalid"):
                    blockers.append(key)
            elif key == "falsification_report":
                tests = data.get("tests")
                if (data.get("artifact_type") != "falsification-report"
                        or data.get("logical_status") == "disproved" or not isinstance(tests, list)
                        or any(not isinstance(t, dict) or t.get("result") == "counterexample"
                               for t in tests)):
                    blockers.append(key)
                elif (not tests or data.get("status") == "draft"
                      or data.get("logical_status") != "screened-not-proved"
                      or any(t.get("result") != "no-counterexample-found" for t in tests)):
                    pending.append(key)
        except (ValueError, OSError, yaml.YAMLError, RecursionError):
            blockers.append(key)
    critical = {"problem_contract", "proof_dag", "lemma_certificate", "manuscript", "release_audit"}
    failed = bool(critical.intersection(missing) or blockers)
    complete = not failed and not pending and not missing and all(v == "pass" for v in audits.values())
    # Uploaded verdicts alone cannot establish independent approval.
    return {
        "pending": pending,
        "blockers": sorted(set(blockers)), "ok": complete, "scope": "inventory", "release_eligible": False,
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
        report.update(scope="release", ok=report["release_eligible"],
                      inventory_verdict=report["verdict"],
                      verdict="fail" if report["release_status"] == "FAIL" else "conditional")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1 if report["release_status"] == "FAIL" else 2


if __name__ == "__main__":
    raise SystemExit(main())
