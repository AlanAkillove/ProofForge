---
name: formalize-proof-dag
description: Implement selected Proof DAG nodes as Lean 4 definitions, lemmas, and theorems while preserving traceability to the Proof DAG and formalization map. Use after statement formalization and fidelity review when Codex should attempt Lean proofs node-by-node without silently changing node statements.
---

# Formalize Proof DAG

## Overview

Use this skill to implement Lean proofs for selected DAG nodes. It operates node-by-node and must keep a trace from each Lean theorem back to the Proof DAG node and informal statement.

## Procedure

1. Read `proof-dag.yaml`, `formalization-map.yaml`, and relevant lemma certificates.
2. Select a topological order: dependencies before dependents.
3. Implement one node or a small coherent batch.
4. Keep theorem names stable and record `node_id` in comments or a trace file.
5. Build after each batch when possible.
6. If a Lean proof requires changing a statement, stop and produce a DAG/formalization repair request.
7. Run `scripts/check_lean_trace.py <proof-dag.yaml> <formalization-map.yaml> <lean-path>` to catch missing trace links.
8. Route completed projects to `$audit-lean-project`.

## Rules

- Do not close release theorems with `sorry`, `admit`, or custom axioms.
- Keep temporary sketches in explicitly non-release files.
- Do not decide semantic fidelity here; that belongs to `$audit-formalization-fidelity`.
- Record toolchain and mathlib versions whenever a Lake project is created or modified.
- Prefer small Lean transactions over broad rewrites.

## Output

Create or update Lean files, `formalization-map.yaml`, and `lean-trace.yaml` using `references/lean-trace-template.yaml` when a project has multiple nodes.
