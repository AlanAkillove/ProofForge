---
name: explore-proof-routes
description: Generate diverse proof routes, constructions, conjectures, and tool experiments for a frozen AI4Math problem. Use after specification and preferably after falsification, when Codex should broaden the search space without committing to one proof.
---

# Explore Proof Routes

## Overview

Use this skill for high-recall mathematical search. The output is a portfolio of genuinely different mechanisms, each with testable predictions and failure modes.

## Diversity Requirement

Routes must differ by mechanism, not by wording. Consider mechanisms such as:

- Extremal or minimal counterexample.
- Induction or recursion.
- Probabilistic method.
- Algebraization or polynomial method.
- Spectral or linear algebra method.
- Generating functions.
- Compactness or local-to-global.
- Symmetry, quotient, or canonical form.
- Search construction, dynamic programming, SAT/SMT, or exact enumeration.
- Reduction to known theorems.

## Procedure

1. Read the problem contract and falsification report.
2. Generate at least three route families when the problem permits it.
3. For each route, state the core mechanism, required lemmas, likely bottleneck, falsifiable prediction, and verification path.
4. Propose small computations only when they test a route-specific claim.
5. Identify routes that change the theorem; route them back to `$specify-math-problem` instead of silently proceeding.

## Output

Write `route-portfolio.yaml` using `references/route-portfolio-template.yaml`. Do not pick a winner inside this skill unless the user explicitly asks; use `$select-proof-strategy` for comparison.
