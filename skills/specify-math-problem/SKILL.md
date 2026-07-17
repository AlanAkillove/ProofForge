---
name: specify-math-problem
description: Convert an informal mathematical goal into a frozen AI4Math problem contract. Use when a theorem, conjecture, construction, classification, optimization target, or research question is not yet precise enough for falsification, proof search, Lean formalization, or audit.
---

# Specify Math Problem

## Overview

Use this skill before proof work. The output is a versioned `problem-contract.yaml` plus a human-readable mirror; downstream agents must not silently change the target theorem.

## Procedure

1. Identify the objective kind: `prove`, `disprove`, `classify`, `construct`, or `optimize`.
2. Freeze objects, domains, types, definitions, quantifiers, assumptions, and conclusion.
3. List forbidden additions: assumptions an agent may not introduce to make the problem easier.
4. Record degenerate cases, minimal nontrivial instances, boundary parameters, and known examples.
5. Record allowed external results and out-of-scope variants.
6. State success criteria and stop conditions.
7. Assign `status: draft` unless the user explicitly approves the contract.

## Required Checks

- Every quantified variable has a domain.
- Nonempty, finite, connected, simple, regular, positive, integral, or nondegenerate assumptions are explicit when relevant.
- The theorem does not depend on an undefined phrase such as "natural", "obvious", "large enough", or "generic" unless that phrase is formalized.
- Equivalent formulations are marked as candidate equivalents until proved equivalent.
- The contract distinguishes the original target from easier variants.

## Output

Create or update:

- `problem-contract.yaml`
- `problem-contract.md` when the user needs a readable version

Use `references/problem-contract-template.yaml` as the canonical schema skeleton.
