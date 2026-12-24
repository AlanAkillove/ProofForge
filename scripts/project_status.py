"""Translate project records into current ProofForge skill names."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ai4math-orchestrate/scripts"))
from check_project_state import inspect_project

ROUTES = {
    "specify-math-problem": ("define-problem", "statement"),
    "map-math-literature": ("verify-literature", "sources"),
    "falsify-math-claim": ("find-counterexamples", "search"),
    "explore-proof-routes": ("develop-proof", "explore"),
    "select-proof-strategy": ("develop-proof", "compare"),
    "build-proof-dag": ("develop-proof", "graph"),
    "prove-proof-node": ("develop-proof", "lemma"),
    "formalize-math-statement": ("formalize-lean", "statement"),
    "formalize-proof-dag": ("formalize-lean", "implementation"),
    "audit-formalization-fidelity": ("audit-formalization", "meaning"),
    "audit-lean-project": ("audit-formalization", "trust"),
    "write-math-manuscript": ("review-research", "draft"),
    "audit-math-release": ("review-research", "release"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    if not args.project.is_dir():
        parser.error("expected an existing project directory")
    state = inspect_project(args.project)
    old = state["next_skill"]
    state["next_skill"], state["task"] = ROUTES[old] if old else (None, None)
    print(json.dumps(state, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
