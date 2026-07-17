---
name: prove-proof-node
description: Attempt to close exactly one node in an AI4Math Proof DAG and produce a lemma certificate. Use when a specific definition, known result, lemma, computation, or main-theorem node needs local proof, computation, Lean sketching, or rejection without changing the node statement.
---

# Prove Proof Node

## Overview

Use this skill for local proof work. One invocation should target one node; if the node statement appears wrong or too weak/strong, request DAG repair instead of editing the statement silently.

## Procedure

1. Read the Proof DAG and identify the target node.
2. Verify that all declared dependencies exist and have adequate status for this attempt.
3. Restate the node exactly before proving it.
4. Produce a local proof, computation, Lean sketch, or rejection.
5. Record dependencies actually used.
6. Record unresolved risks, edge cases, and downstream impact.
7. Write a lemma certificate.

## Allowed Outcomes

- `proved`: local proof is complete at the claimed evidence level.
- `conditional`: proof depends on explicit unresolved assumptions.
- `rejected`: node is false, malformed, or unsupported.
- `repair-requested`: node statement, dependencies, or scope must change.

## Rules

- Do not change the target node statement to make it provable.
- Do not use undeclared dependencies without listing them as dependency additions.
- Do not promote a computation beyond its coverage limits.
- If a counterexample is found, stop and report it.

Use `references/lemma-certificate-template.yaml` and `scripts/new_lemma_certificate.py` for file-based workflows.
