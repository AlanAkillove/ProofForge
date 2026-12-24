---
name: ai4math-orchestrate
description: Route an AI4Math research project through artifact-gated stages. Use when Codex needs to inspect project status, choose the next AI4Math workflow skill, enforce gates, record handoffs, or prevent proof/research work from advancing without required contracts, falsification reports, Proof DAGs, Lean audits, or release audits.
---

# AI4Math Orchestrate

## Overview

Use this skill as the project dispatcher. It reads frozen artifacts, decides the next valid workflow step, and records blockers; it must not personally prove the theorem, judge novelty, or audit its own generated proof.

## Workflow

1. Locate project artifacts under `ai4math/`, `artifacts/`, or the user-provided path.
2. Run `scripts/check_project_state.py <project-dir>` when artifacts are on disk.
3. Determine the current stage using `references/state-machine.md`.
4. Check hard gates before recommending the next skill.
5. Output a routing note: current stage, missing artifacts, next skill, and any stop conditions.

## Stage Order

`IDEA -> SPECIFIED -> FALSIFICATION_SCREENED -> BLUEPRINTED -> INFORMALLY_CLOSED -> FORMALIZED -> AUDITED -> WRITTEN -> RELEASE_CANDIDATE`

Optional stages such as literature mapping, route exploration, strategy selection, and manuscript writing may be inserted when their artifacts exist or the user requests them.

## Hard Gates

Stop or route backward if any of these occur:

- The target theorem, assumptions, or conclusion changed without a new `problem-contract`.
- A valid counterexample was found.
- The Proof DAG has cycles, missing dependencies, or an unclosed required leaf.
- A published Lean theorem depends on `sorryAx` or unapproved axioms.
- The Lean statement weakens the conclusion, strengthens assumptions, or loses nondegeneracy conditions.
- The release claim conflicts with verified literature or cites nonexistent support.

## Skill Routing

- No frozen theorem: use `$specify-math-problem`.
- Frozen theorem but no counterexample screen: use `$falsify-math-claim`.
- Selected route but no dependency graph: use `$build-proof-dag`.
- Lean statement exists but semantic fidelity is unknown: use `$audit-formalization-fidelity`.
- Lean project exists and claims verification: use `$audit-lean-project`.

## Independence Rule

When routing to an audit, provide only frozen source artifacts and final target artifacts. Do not include generator self-justification, hidden discussion, or persuasive summaries unless the auditor explicitly asks for context after issuing an initial verdict.

Read `references/state-machine.md` for full gate definitions when the project is nontrivial or the route is ambiguous.
Treat stage as progress only. If release_eligible is false, report the blocking review status.
