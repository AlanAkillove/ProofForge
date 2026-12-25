#!/usr/bin/env python3
"""Validate the repository-level Codex plugin manifest."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path, default=Path(".codex-plugin/plugin.json"))
    args = parser.parse_args()

    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    errors = []
    if not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", data.get("name", "")):
        errors.append("name must be kebab-case")
    if not re.match(r"^\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?$", data.get("version", "")):
        errors.append("version must be semver-like")
    if data.get("license") != "MIT":
        errors.append("license must be MIT")
    if data.get("skills") != "./plugin/skills/":
        errors.append("skills must point to ./plugin/skills/")
    interface = data.get("interface", {})
    for key in ["displayName", "shortDescription", "longDescription", "developerName", "category", "defaultPrompt"]:
        if key not in interface:
            errors.append(f"missing interface.{key}")
    skills_path = args.manifest.parents[1] / "plugin/skills"
    if not skills_path.exists():
        errors.append("skills path does not exist")

    print(json.dumps({"ok": not errors, "errors": errors}, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
