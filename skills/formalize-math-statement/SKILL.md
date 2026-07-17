---
name: formalize-math-statement
description: Translate frozen informal mathematical statements, definitions, and selected Proof DAG nodes into Lean 4 while producing a formalization map. Use before Lean proof implementation when Codex must preserve quantifiers, assumptions, conclusions, domains, nondegeneracy conditions, symbol choices, and probe examples for later fidelity audit.
---

# Formalize Math Statement

## Overview

Use this skill to formalize statements before proving them. The main output is a `formalization-map.yaml` plus statement-only Lean code; it is not a proof-completion skill.

## Procedure

1. Read the frozen `problem-contract.yaml` and relevant `proof-dag.yaml` nodes.
2. Choose Lean/mathlib definitions and record the choice for every informal object.
3. Build a symbol table from informal notation to Lean identifiers.
4. Map every informal assumption and conclusion to a Lean expression.
5. Add positive, negative, boundary, and counterfactual probes when feasible.
6. Create statement-only Lean declarations with `:= by` omitted when possible, or with `:= by sorry` only in non-release sketch files clearly marked as statements.
7. Run `scripts/check_formalization_map.py <formalization-map.yaml>`.
8. Route to `$audit-formalization-fidelity` before treating any Lean proof as evidence.

## Hard Rules

- Do not weaken the conclusion to make Lean easier.
- Do not strengthen assumptions without recording an approved contract change.
- Do not hide nonemptiness, finiteness, connectedness, positivity, or nondegeneracy conditions.
- Do not encode the answer into a definition.
- Do not claim that a statement compiles faithfully until an independent fidelity audit is done.

## Output

Use `references/formalization-map-template.yaml`. For Lean code, keep statement files separate from proof implementation when possible, for example `lean/Statements.lean` and `lean/Proofs.lean`.
