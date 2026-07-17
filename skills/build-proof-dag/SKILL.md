---
name: build-proof-dag
description: Convert a selected mathematical proof route into a machine-checkable Proof DAG. Use when a proof idea, route portfolio, or informal outline needs stable lemma IDs, exact statements, dependencies, failure modes, verification requirements, and status tracking before node proving or Lean formalization.
---

# Build Proof DAG

## Overview

Use this skill to turn proof prose into a dependency graph. A DAG node is a contract: later agents may prove it, reject it, or request a statement revision, but must not silently change it.

## Node Requirements

Each node must include:

- Stable `id`.
- `kind`: `definition`, `known-result`, `lemma`, `computation`, or `main-theorem`.
- Exact `statement`.
- Local assumptions and definitions.
- `depends_on` list.
- Proof method.
- Failure modes.
- Required verification.
- Status and evidence links.

## Procedure

1. Identify the root theorem node.
2. Split the proof into lemmas until every leaf is either a definition, allowed known result, computation, or explicitly unproved lemma.
3. Replace "obvious", "standard", "similar", and "routine" with precise nodes or allowed references.
4. Mark high-risk nodes for computation, independent review, or Lean formalization.
5. Run `scripts/validate_proof_dag.py <proof-dag.yaml>`.
6. If validation fails, repair the DAG before proof-node work continues.

## Hard Rules

- The graph must be acyclic.
- Every dependency must exist.
- The root must be reachable from all required nodes in reverse dependency order.
- A narrative phrase is not a valid leaf proof.
- Changing a node statement invalidates certificates attached to that node.

Use `references/proof-dag-template.yaml` for the artifact shape.
