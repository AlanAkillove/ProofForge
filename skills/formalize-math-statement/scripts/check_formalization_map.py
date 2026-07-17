#!/usr/bin/env python3
"""Validate the basic structure of an AI4Math formalization map."""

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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("formalization_map", type=Path)
    args = parser.parse_args()

    data = load_mapping(args.formalization_map)
    errors: list[str] = []
    warnings: list[str] = []

    if data.get("artifact_type") != "formalization-map":
        errors.append("artifact_type must be formalization-map")
    if not data.get("contract_hash"):
        warnings.append("contract_hash is empty")
    if not data.get("lean_toolchain"):
        warnings.append("lean_toolchain is empty")

    symbols = data.get("symbols", [])
    clauses = data.get("clauses", [])
    dag_nodes = data.get("dag_nodes", [])
    if not isinstance(symbols, list) or not symbols:
        errors.append("symbols must be a nonempty list")
    if not isinstance(clauses, list) or not clauses:
        errors.append("clauses must be a nonempty list")
    if not isinstance(dag_nodes, list):
        errors.append("dag_nodes must be a list")

    for index, clause in enumerate(clauses if isinstance(clauses, list) else []):
        if not isinstance(clause, dict):
            errors.append(f"clauses[{index}] is not a mapping")
            continue
        if not clause.get("informal_clause"):
            errors.append(f"clauses[{index}] missing informal_clause")
        if not clause.get("lean_expression"):
            errors.append(f"clauses[{index}] missing lean_expression")
        direction = clause.get("direction")
        if direction not in {"assumption", "conclusion", "definition", "equivalence", "example"}:
            warnings.append(f"clauses[{index}] unusual direction {direction!r}")

    report = {"ok": not errors, "errors": errors, "warnings": warnings}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
