---
name: select-proof-strategy
description: Use when asked to compare existing proof routes and recommend one based on evidence and cost.
---

# Select Proof Strategy

## Overview

Use this skill to stop exploration and choose a route. It should be skeptical, comparative, and explicit about tradeoffs.

## Evaluation Criteria

- Correctness evidence.
- Explanatory value.
- Number and difficulty of new lemmas.
- Falsification pressure already survived.
- Computation or formalization feasibility.
- Literature overlap and novelty risk.
- Cost and expected time.
- Recoverability if the key lemma fails.
- Fit with the user's mathematical taste and publication target.

## Procedure

1. Read `route-portfolio.yaml`, `problem-contract.yaml`, `falsification-report.yaml`, and available literature notes.
2. Score routes using a transparent rubric; run `scripts/score_routes.py` when the portfolio contains numeric scores.
3. Select one primary route and at most two backups.
4. State discarded routes and why they were discarded.
5. Emit a `route-decision.yaml`.

## Output

Use `references/route-decision-template.yaml`. A route decision is permission to build a Proof DAG, not evidence that the theorem is true.
