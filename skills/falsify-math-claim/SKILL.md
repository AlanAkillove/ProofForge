---
name: falsify-math-claim
description: Use when asked to search for counterexamples to a stated claim and record the limits of the search.
---

# Falsify Math Claim

## Overview

Use this skill to try to break the claim first. A failed counterexample search may justify continuing, but it never proves the theorem.

## Required Attack Classes

- Minimal nontrivial instances.
- Boundary parameters and equality cases.
- Degenerate structures: empty, singleton, disconnected, repeated, zero, singular, non-simple, parity edge cases.
- Quantifier order changes and domain shrink/extension.
- Modular obstructions such as mod `p`, parity, sign, dimension, or monotonicity barriers.
- Specializations that collide with known theorems.
- Hypothesis deletion, weakening, or strengthening tests.
- Isomorphism-reduced enumeration for finite objects.

## Procedure

1. Read the frozen `problem-contract.yaml`.
2. Build an attack plan covering the required classes relevant to the domain.
3. Prefer exact arithmetic and exhaustive finite enumeration when feasible.
4. Save code, command, environment, random seed, output summary, and output hash.
5. If a counterexample is found, stop and report it in reproducible form.
6. Otherwise write `falsification-report.yaml` with `logical_status: screened-not-proved` or `inconclusive`.

## Output Rule

Never write "verified" or "proved" in the falsification verdict. Use "no counterexample found within stated coverage" and make the coverage limits explicit.

Use `scripts/new_falsification_report.py` to create a report skeleton when starting from files.

## Review guidance

For the bundled K6 case, run `python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute` from the repository root. Keep the conclusion specific to the target and search domain. An empty draft or interrupted search is inconclusive.
