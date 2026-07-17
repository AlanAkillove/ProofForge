#!/usr/bin/env python3
"""Check that Lean files contain trace links for formalized Proof DAG nodes."""

from __future__ import annotations

import argparse
import json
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


def lean_files(path: Path) -> list[Path]:
    if path.is_file() and path.suffix == ".lean":
        return [path]
    return sorted(p for p in path.rglob("*.lean") if ".lake" not in p.parts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("proof_dag", type=Path)
    parser.add_argument("formalization_map", type=Path)
    parser.add_argument("lean_path", type=Path)
    parser.add_argument("--lean-trace", type=Path)
    args = parser.parse_args()

    dag = load_mapping(args.proof_dag)
    fmap = load_mapping(args.formalization_map)
    trace_path = args.lean_trace
    if trace_path is None:
        candidate = args.formalization_map.parent / "lean-trace.yaml"
        trace_path = candidate if candidate.exists() else None
    trace = load_mapping(trace_path) if trace_path else {}
    node_ids = {node.get("id") for node in dag.get("nodes", []) if isinstance(node, dict)}
    formalized = {
        node.get("node_id"): node
        for node in fmap.get("dag_nodes", [])
        if isinstance(node, dict) and node.get("node_id")
    }
    traced = {
        node.get("node_id"): node
        for node in trace.get("nodes", [])
        if isinstance(node, dict) and node.get("node_id")
    }
    missing_from_dag = sorted(str(node_id) for node_id in formalized if node_id not in node_ids)

    text_by_file = {}
    for file_path in lean_files(args.lean_path):
        text_by_file[str(file_path)] = file_path.read_text(encoding="utf-8", errors="replace")
    all_text = "\n".join(text_by_file.values())

    missing_trace = []
    missing_lean_name = []
    for node_id, entry in formalized.items():
        lean_name = str(entry.get("lean_name", ""))
        if lean_name and lean_name not in all_text:
            missing_lean_name.append({"node_id": node_id, "lean_name": lean_name})
        trace_tokens = [f"node_id: {node_id}", f"node-id: {node_id}", f"DAG:{node_id}", f"AI4Math:{node_id}"]
        if not any(token in all_text for token in trace_tokens):
            missing_trace.append(str(node_id))
        trace_entry = traced.get(node_id)
        if trace_entry is None:
            missing_trace.append(str(node_id))
            continue
        lean_file = trace_entry.get("lean_file")
        if lean_file:
            lean_file_path = Path(str(lean_file))
            if not lean_file_path.is_absolute():
                cwd_candidate = lean_file_path
                project_candidate = args.proof_dag.parent.parent / lean_file_path.name
                lean_file_path = cwd_candidate if cwd_candidate.exists() else project_candidate
            if not lean_file_path.exists():
                missing_trace.append(f"{node_id}: missing file {lean_file}")
        if trace_entry.get("proof_status") != entry.get("status"):
            missing_trace.append(
                f"{node_id}: trace status {trace_entry.get('proof_status')} != formalization status {entry.get('status')}"
            )

    errors = []
    if missing_from_dag:
        errors.append({"missing_from_dag": missing_from_dag})
    warnings = []
    if missing_lean_name:
        errors.append({"missing_lean_name": missing_lean_name})
    if missing_trace:
        errors.append({"missing_trace_comment": missing_trace})

    report = {
        "ok": not errors,
        "lean_files": len(text_by_file),
        "formalized_nodes": len(formalized),
        "trace_nodes": len(traced),
        "errors": errors,
        "warnings": warnings,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
