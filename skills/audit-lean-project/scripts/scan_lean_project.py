#!/usr/bin/env python3
"""Static Lean project scanner for AI4Math trust-audit triage."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


PATTERNS = [
    ("critical", "sorry", re.compile(r"\bsorry\b")),
    ("critical", "admit", re.compile(r"\badmit\b")),
    ("critical", "sorryAx", re.compile(r"\bsorryAx\b")),
    ("major", "axiom", re.compile(r"^\s*axiom\s+", re.MULTILINE)),
    ("major", "opaque", re.compile(r"^\s*opaque\s+", re.MULTILINE)),
    ("major", "unsafe", re.compile(r"\bunsafe\b")),
    ("major", "extern", re.compile(r"\bextern\b|^\s*@[^\n]*extern", re.MULTILINE)),
    ("major", "trustCompiler", re.compile(r"\btrustCompiler\b|Lean\.trustCompiler")),
    ("major", "implemented_by", re.compile(r"\bimplemented_by\b")),
    ("note", "native_decide", re.compile(r"\bnative_decide\b")),
    ("note", "classical", re.compile(r"\bClassical\b|open\s+Classical")),
]


def iter_lean_files(path: Path) -> list[Path]:
    if path.is_file() and path.suffix == ".lean":
        return [path]
    return sorted(p for p in path.rglob("*.lean") if ".lake" not in p.parts)


def line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    args = parser.parse_args()

    root = args.path.resolve()
    files = iter_lean_files(root)
    findings = []
    for file_path in files:
        text = file_path.read_text(encoding="utf-8", errors="replace")
        for severity, name, pattern in PATTERNS:
            for match in pattern.finditer(text):
                findings.append(
                    {
                        "severity": severity,
                        "pattern": name,
                        "file": str(file_path),
                        "line": line_number(text, match.start()),
                    }
                )

    metadata = {}
    search_root = root if root.is_dir() else root.parent
    for name in ["lean-toolchain", "lakefile.lean", "lake-manifest.json"]:
        candidate = search_root / name
        if candidate.exists():
            metadata[name] = str(candidate)

    report = {
        "ok": not any(f["severity"] == "critical" for f in findings),
        "lean_files": len(files),
        "metadata_files": metadata,
        "findings": findings,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if not report["ok"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
