"""Compare a trusted proof snapshot with a candidate and replay its fixed claim."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import sys

import jsonschema

from review_claim import local, read, require, review_loaded

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/build-proof-dag/scripts"))
from impact import affected_nodes
from validate_proof_dag import validate
sys.path.pop(0)

SCHEMA = jsonschema.Draft202012Validator(read(ROOT / "schemas/proof-dag.schema.json"))


def snapshot(root):
    graph = read(local(root, "proof-dag.json"))
    require(SCHEMA.is_valid(graph), "INVALID_DAG_SCHEMA")
    require(validate(graph, set())["ok"], "INVALID_GRAPH")
    claim = read(local(root, "claim.json"))
    require(isinstance(claim, dict), "INVALID_CLAIM")
    require(all(graph[key] == claim.get(key) for key in ("project_id", "artifact_id"))
            and graph["root"] == claim.get("node_id"), "CLAIM_GRAPH_MISMATCH")
    return graph, claim, {row["id"]: row for row in graph["nodes"]}


def bindings(root, node):
    result = {}
    for name in node["verification"]["evidence"]:
        path = local(root, name)
        require(path.stat().st_size <= 1_000_000, "EVIDENCE_TOO_LARGE")
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def impact_path(graph, root, changed):
    """One shortest path from an affected prerequisite to the root."""
    queue = deque([root])
    parent = {root: None}
    while queue:
        current = queue.popleft()
        if current in changed:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return path
        for dep in graph[current]:
            if dep not in parent:
                parent[dep] = current
                queue.append(dep)
    return []


def aligned(node, claim):
    return (node["statement"] == claim.get("statement")
            and node.get("assumptions", []) == claim.get("assumptions")
            and node.get("local_definitions", []) == claim.get("definitions")
            and node["verification"]["required"] == claim.get("required"))


def compare(baseline, project, recompute=False):
    baseline, project = baseline.resolve(), project.resolve()
    require(not baseline.is_relative_to(project) and not project.is_relative_to(baseline),
            "OVERLAPPING_SNAPSHOTS")
    old, target, before = snapshot(baseline)
    new, claim, after = snapshot(project)
    root = old["root"]
    require(root == new["root"] and before.keys() == after.keys(), "NODE_SET_CHANGED")
    require(aligned(before[root], target), "INVALID_BASELINE_MAPPING")
    graph = {key: row["depends_on"] for key, row in after.items()}
    changed, broken = {}, set()
    for key, row in after.items():
        prior = before[key]
        fields = sorted(k for k in prior.keys() | row.keys()
                        if k not in prior or k not in row or prior[k] != row[k])
        original = bindings(baseline, prior)
        try:
            current = bindings(project, row)
        except (ValueError, OSError):
            current = None
        if current != original:
            broken.add(key)
            fields.append("evidence_binding")
        if row["verification"]["required"] != prior["verification"]["required"]:
            broken.add(key)
        if fields:
            changed[key] = fields

    if claim != target:
        changed.setdefault(root, []).append("claim")
    if not aligned(after[root], claim):
        changed.setdefault(root, []).append("mapping")
    context = set(old) | set(new)
    for field in sorted(context - {"nodes", "created_by", "created_at"}):
        if field not in old or field not in new or old[field] != new[field]:
            for key in graph:
                changed.setdefault(key, []).append("dag." + field)
    affected = affected_nodes(graph, set(changed))
    claim_report, code = review_loaded(
        project, target, claim, root, recompute and aligned(after[root], claim)
    )
    if broken or code == 1:
        code = 1
    elif root in affected or code == 2:
        code = 2
    result = dict(scope="revision", revision_status=("PASS", "FAIL", "UNKNOWN")[code],
                  release_eligible=False, release_status="FAIL" if code == 1 else "UNKNOWN",
                  changed=changed, broken_bindings=sorted(broken), affected_nodes=sorted(affected),
                  impact_path=impact_path(graph, root, set(changed)),
                  provenance_changed=any(old.get(k) != new.get(k) for k in ("created_by", "created_at")),
                  root_affected=root in affected, claim_review=claim_report)
    if broken:
        result["next_action"] = "REPAIR_BINDINGS"
    elif root in affected and code == 2:
        result["next_action"] = "REVIEW_DEPENDENCIES"
    else:
        result["next_action"] = claim_report["next_action"]
    return result, code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--recompute", action="store_true")
    args = parser.parse_args()
    try:
        report, code = compare(args.baseline, args.project, args.recompute)
    except (OSError, ValueError, RecursionError) as exc:
        reason = str(exc) if type(exc) is ValueError else "INPUT_ERROR"
        report = dict(scope="revision", revision_status="FAIL", findings=[reason],
                      release_eligible=False, release_status="FAIL")
        code = 1
    print(json.dumps(report, sort_keys=True, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
