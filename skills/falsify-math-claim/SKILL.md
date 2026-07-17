---
name: falsify-math-claim
description: Actively search for counterexamples and fragile boundary cases before attempting a long mathematical proof. Use for AI4Math projects after a problem contract exists, especially in discrete math, graph theory, combinatorics, number theory, matroids, finite classification, inequalities, recurrences, or claims with computable small instances.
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
