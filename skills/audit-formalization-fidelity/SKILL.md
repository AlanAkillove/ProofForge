---
name: audit-formalization-fidelity
description: Independently audit whether a Lean 4 formal statement faithfully represents the original natural-language mathematical problem. Use when a theorem, definition, conjecture, or Proof DAG node has been translated into Lean and must be checked for semantic drift before trusting any formal proof.
---

# Audit Formalization Fidelity

## Overview

Use this skill to compare meanings, not proof completeness. A Lean proof can be valid while proving the wrong or weakened statement; this audit is designed to catch that failure mode.

## Independence Rule

Start from frozen source artifacts and Lean files. Do not rely on the formalizer's explanation until after an initial issue list is written.

## Attack Surface

Check for:

- Weakened conclusion.
- Strengthened assumptions.
- Changed quantifier order or scope.
- Narrowed type or domain.
- Vacuity from empty types, empty sets, inconsistent hypotheses, or impossible premises.
- Lost nonemptiness, finiteness, connectedness, simplicity, positivity, regularity, or nondegeneracy.
- Existence replacing explicit construction, or vice versa.
- Wrong quotient, equivalence relation, coercion, or stronger/weaker variant.
- Definitions that encode the answer into the object.

## Procedure

1. Build a clause-by-clause table from informal statement to Lean expression.
2. For every informal variable, assumption, and conclusion, find the Lean counterpart.
3. For every Lean assumption, decide whether it is present in the informal contract or approved dependencies.
4. Design positive, negative, boundary, and counterfactual probes.
5. Mark each mismatch as `critical`, `major`, `minor`, or `note`.
6. Emit an `audit-report` with verdict `pass`, `conditional`, or `fail`.

## Report Standard

Use `references/fidelity-audit-checklist.md` for detailed checks. A `pass` requires both semantic coverage and no critical drift; a passing Lean build is not evidence for fidelity.
