#!/usr/bin/env python3
"""Score route portfolios with an explicit AI4Math strategy rubric."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


FIELDS = [
    "correctness_evidence",
    "explanatory_value",
    "verification_feasibility",
    "formalization_feasibility",
    "recoverability",
]
INVERTED_FIELDS = ["lemma_difficulty", "novelty_risk", "expected_cost"]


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


def route_score(route: dict) -> tuple[int, list[str]]:
    scores = route.get("scores", {})
    notes: list[str] = []
    if not isinstance(scores, dict):
        return 0, ["missing scores mapping"]
    total = 0
    for field in FIELDS:
        value = int(scores.get(field, 0) or 0)
        total += value
    for field in INVERTED_FIELDS:
        value = int(scores.get(field, 0) or 0)
        total -= value
    if route.get("theorem_changes_required"):
        total -= 100
        notes.append("requires theorem change")
    if not route.get("falsifiable_predictions"):
        total -= 5
        notes.append("missing falsifiable predictions")
    return total, notes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("route_portfolio", type=Path)
    args = parser.parse_args()

    data = load_mapping(args.route_portfolio)
    routes = data.get("routes", [])
    if not isinstance(routes, list):
        raise SystemExit("routes must be a list")

    ranked = []
    for route in routes:
        if not isinstance(route, dict):
            continue
        score, notes = route_score(route)
        ranked.append({"id": route.get("id"), "score": score, "notes": notes})
    ranked.sort(key=lambda item: item["score"], reverse=True)
    print(json.dumps({"ranked_routes": ranked}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
