#!/usr/bin/env python3
"""Create a falsification report skeleton on stdout."""

from __future__ import annotations

import argparse
import hashlib
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("problem_contract", type=Path)
    parser.add_argument("--project-id", default="project-slug")
    args = parser.parse_args()

    digest = sha256(args.problem_contract)
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    print(f'''schema_version: "0.1"
artifact_id: "falsification-report/{args.project_id}"
artifact_type: "falsification-report"
project_id: "{args.project_id}"
created_at: "{now}"
created_by:
  actor: "script"
  model_or_tool: "new_falsification_report.py"
source_artifacts:
  - artifact_id: "problem-contract/{args.project_id}"
    sha256: "{digest}"
status: "draft"
supersedes: null
contract_hash: "{digest}"
tests: []
coverage_limits: []
logical_status: "inconclusive"
''')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
