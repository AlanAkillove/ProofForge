#!/usr/bin/env python3
"""Validate basic Codex skill folder structure without local Codex internals."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import yaml


NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError("missing YAML frontmatter")
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError("unterminated YAML frontmatter")
    data = yaml.safe_load(text[4:end])
    if not isinstance(data, dict):
        raise ValueError("frontmatter is not a mapping")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("skills_dir", type=Path, default=Path("skills"))
    args = parser.parse_args()

    errors = []
    checked = 0
    folders = args.skills_dir.iterdir() if args.skills_dir.is_dir() else []
    for skill_dir in sorted(p for p in folders if p.is_dir() and p.name != "__pycache__"):
        checked += 1
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            errors.append({"skill": skill_dir.name, "error": "missing SKILL.md"})
            continue
        try:
            frontmatter = parse_frontmatter(skill_md)
        except Exception as exc:
            errors.append({"skill": skill_dir.name, "error": str(exc)})
            continue
        name = frontmatter.get("name")
        description = frontmatter.get("description")
        if name != skill_dir.name:
            errors.append({"skill": skill_dir.name, "error": f"frontmatter name {name!r} does not match folder"})
        if not isinstance(name, str) or not NAME_RE.match(name):
            errors.append({"skill": skill_dir.name, "error": "invalid skill name"})
        if not isinstance(description, str) or len(description.strip()) < 40:
            errors.append({"skill": skill_dir.name, "error": "description is too short or missing"})
        openai_yaml = skill_dir / "agents" / "openai.yaml"
        if not openai_yaml.exists():
            errors.append({"skill": skill_dir.name, "error": "missing agents/openai.yaml"})
        else:
            data = yaml.safe_load(openai_yaml.read_text(encoding="utf-8"))
            interface = data.get("interface", {}) if isinstance(data, dict) else {}
            prompt = interface.get("default_prompt") if isinstance(interface, dict) else None
            if not isinstance(prompt, str) or f"${skill_dir.name}" not in prompt:
                errors.append({"skill": skill_dir.name, "error": "default_prompt must mention the skill"})

    if not checked:
        errors.append({"error": "no skills found"})
    print(json.dumps({"ok": not errors, "checked": checked, "errors": errors}, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
