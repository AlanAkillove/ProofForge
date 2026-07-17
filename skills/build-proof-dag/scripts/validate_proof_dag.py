#!/usr/bin/env python3
"""Validate the structural integrity of an AI4Math Proof DAG."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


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
    args = parser.parse_args()

    dag = load_mapping(args.proof_dag)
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
        if status not in {"unstarted", "candidate", "checked", "formally-verified", "rejected"}:
            warnings.append(f"{node_id}: unusual status {status!r}")

    if root and root not in by_id:
        errors.append(f"root node {root!r} is not present")

    graph: dict[str, list[str]] = {}
    for node_id, node in by_id.items():
        deps = node.get("depends_on", [])
        if not isinstance(deps, list):
            deps = []
        graph[node_id] = []
        for dep in deps:
            if dep not in by_id:
                errors.append(f"{node_id}: missing dependency {dep!r}")
            elif dep == node_id:
                errors.append(f"{node_id}: self dependency")
            else:
                graph[node_id].append(dep)

    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node_id: str, stack: list[str]) -> None:
        if node_id in visiting:
            cycle = " -> ".join(stack + [node_id])
            errors.append(f"cycle detected: {cycle}")
            return
        if node_id in visited:
            return
        visiting.add(node_id)
        for dep in graph.get(node_id, []):
            dfs(dep, stack + [node_id])
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in by_id:
        dfs(node_id, [])

    reachable_from_root: set[str] = set()

    def collect(node_id: str) -> None:
        if node_id in reachable_from_root:
            return
        reachable_from_root.add(node_id)
        for dep in graph.get(node_id, []):
            collect(dep)

    if root in by_id:
        collect(root)
        for node_id in by_id:
            if node_id not in reachable_from_root:
                warnings.append(f"{node_id}: not used by root {root}")

    report = {"ok": not errors, "errors": errors, "warnings": warnings}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
