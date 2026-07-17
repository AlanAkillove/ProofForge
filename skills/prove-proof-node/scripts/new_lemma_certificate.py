#!/usr/bin/env python3
"""Create a lemma certificate skeleton for one Proof DAG node."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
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


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("proof_dag", type=Path)
    parser.add_argument("node_id")
    parser.add_argument("--project-id", default="project-slug")
    args = parser.parse_args()

    dag = load_mapping(args.proof_dag)
    nodes = dag.get("nodes", [])
    node = next((item for item in nodes if isinstance(item, dict) and item.get("id") == args.node_id), None)
    if node is None:
        raise SystemExit(f"node not found: {args.node_id}")

    statement = str(node.get("statement", ""))
    digest = sha256_text(statement)
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    print(f'''schema_version: "0.1"
artifact_id: "lemma-certificate/{args.node_id}"
artifact_type: "lemma-certificate"
project_id: "{args.project_id}"
created_at: "{now}"
created_by:
  actor: "script"
  model_or_tool: "new_lemma_certificate.py"
source_artifacts:
  - artifact_id: "{dag.get("artifact_id", "proof-dag")}"
    sha256: ""
status: "draft"
supersedes: null
node_id: "{args.node_id}"
node_statement_hash: "{digest}"
outcome: "conditional"
proof_text: ""
dependencies_used: []
new_dependencies_requested: []
tools: []
checks: []
known_risks: []
downstream_impact: []
''')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
