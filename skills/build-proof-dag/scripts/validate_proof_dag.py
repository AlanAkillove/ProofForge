#!/usr/bin/env python3
"""Validate the structural integrity of an AI4Math Proof DAG."""

from __future__ import annotations

import argparse
import json
from graphlib import CycleError, TopologicalSorter
from pathlib import Path


from impact import affected_nodes


def load_mapping(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise SystemExit("PyYAML is required for YAML input: python -m pip install pyyaml") from exc
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise SystemExit(f"{path} does not contain a mapping")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("proof_dag", type=Path)
    parser.add_argument("--changed", action="append", default=[], metavar="ID",
                        help="Report affected nodes (repeat for multiple changes)")
    args = parser.parse_args()

    dag = load_mapping(args.proof_dag)
    report = validate(dag, set(args.changed))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


def validate(dag: dict, changed: set[str]) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    if dag.get("artifact_type") != "proof-dag":
        errors.append("artifact_type must be proof-dag")

    root = dag.get("root")
    nodes = dag.get("nodes")
    if not isinstance(root, str) or not root:
        errors.append("root must be a nonempty string")
    if not isinstance(nodes, list) or not nodes:
        errors.append("nodes must be a nonempty list")
        nodes = []

    by_id: dict[str, dict] = {}
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"nodes[{index}] is not a mapping")
            continue
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id:
            errors.append(f"nodes[{index}] has missing id")
            continue
        if node_id in by_id:
            errors.append(f"duplicate node id: {node_id}")
        by_id[node_id] = node
        if not node.get("statement"):
            errors.append(f"{node_id}: missing statement")
        if not isinstance(node.get("depends_on", []), list):
            errors.append(f"{node_id}: depends_on must be a list")
        status = node.get("status")
        if not isinstance(status, str) or status not in {"unstarted", "candidate", "checked", "formally-verified", "rejected"}:
            warnings.append(f"{node_id}: unusual status {status!r}")

    if isinstance(root, str) and root and root not in by_id:
        errors.append(f"root node {root!r} is not present")

    graph: dict[str, list[str]] = {}
    for node_id, node in by_id.items():
        deps = node.get("depends_on", [])
        if not isinstance(deps, list):
            deps = []
        graph[node_id] = []
        for dep in deps:
            if not isinstance(dep, str) or dep not in by_id:
                errors.append(f"{node_id}: missing dependency {dep!r}")
            elif dep == node_id:
                errors.append(f"{node_id}: self dependency")
            else:
                graph[node_id].append(dep)

    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        errors.append("cycle detected: " + " -> ".join(exc.args[1]))

    for unknown in sorted(changed.difference(graph)):
        errors.append(f"unknown changed node: {unknown}")

    if isinstance(root, str) and root in graph:
        reached = set()
        pending = [root]
        while pending:
            current = pending.pop()
            if current not in reached:
                reached.add(current)
                pending.extend(graph[current])
        for node_id in graph:
            if node_id not in reached:
                warnings.append(f"{node_id}: not used by root {root}")

    report = {"ok": not errors, "errors": errors, "warnings": warnings}
    if changed and not errors:
        affected = affected_nodes(graph, changed)
        report["affected_nodes"] = [node for node in graph if node in affected]
        report["root_affected"] = root in affected
    return report


if __name__ == "__main__":
    raise SystemExit(main())
