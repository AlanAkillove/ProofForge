#!/usr/bin/env python3
"""Validate AI4Math YAML/JSON artifacts against repository schemas."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import jsonschema
import yaml


SCHEMA_BY_TYPE = {
    "problem-contract": "problem-contract.schema.json",
    "falsification-report": "falsification-report.schema.json",
    "literature-ledger": "literature-ledger.schema.json",
    "route-portfolio": "route-portfolio.schema.json",
    "route-decision": "route-decision.schema.json",
    "proof-dag": "proof-dag.schema.json",
    "lemma-certificate": "lemma-certificate.schema.json",
    "formalization-map": "formalization-map.schema.json",
    "lean-trace": "lean-trace.schema.json",
    "audit-report": "audit-report.schema.json",
}


def load_data(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("artifact is not a mapping")
    return data


def artifact_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    files = []
    for pattern in ("*.yaml", "*.yml", "*.json"):
        files.extend(path.rglob(pattern))
    ignored_parts = {".git", ".lake", "__pycache__", ".pytest_cache"}
    ignored_names = {"lake-manifest.json"}
    return sorted(p for p in files if not ignored_parts.intersection(p.parts) and p.name not in ignored_names)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--schemas", type=Path, default=Path(__file__).resolve().parents[1] / "schemas")
    parser.add_argument("--allow-unknown", action="store_true")
    args = parser.parse_args()

    schema_cache = {}
    errors = []
    checked = 0
    skipped = []
    seen = {}
    for input_path in args.paths:
        files = artifact_files(input_path)
        if not files:
            errors.append({"file": str(input_path), "error": "no artifacts found"})
        for path in files:
            try:
                data = load_data(path)
            except Exception as exc:
                errors.append({"file": str(path), "error": str(exc)})
                continue
            artifact_type = data.get("artifact_type")
            if not isinstance(artifact_type, str):
                errors.append({"file": str(path), "error": "expected string artifact_type"})
                continue
            schema_name = SCHEMA_BY_TYPE.get(artifact_type)
            if not schema_name:
                message = f"unknown artifact_type {artifact_type!r}"
                if args.allow_unknown:
                    skipped.append(str(path))
                else:
                    errors.append({"file": str(path), "error": message})
                continue
            schema_path = args.schemas / schema_name
            if schema_path not in schema_cache:
                schema_cache[schema_path] = json.loads(schema_path.read_text(encoding="utf-8"))
            try:
                jsonschema.validate(data, schema_cache[schema_path])
                project, artifact = data.get("project_id"), data.get("artifact_id")
                if not all(isinstance(v, str) and v.strip() for v in (project, artifact)):
                    errors.append({"file": str(path), "error": "invalid project or artifact id"})
                    continue
                key = project, artifact
                previous = seen.setdefault(key, path.resolve())
                if previous != path.resolve():
                    errors.append({"file": str(path), "error": "duplicate artifact id", "id": artifact})
                    continue
                checked += 1
            except jsonschema.ValidationError as exc:
                errors.append({"file": str(path), "error": exc.message, "path": list(exc.path)})

    if not checked and not errors:
        errors.append({"error": "no recognized artifacts"})
    report = {"ok": not errors, "checked": checked, "skipped": skipped, "errors": errors}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
