---
name: formalize-lean
description: Translate mathematical statements into Lean 4 or implement reviewed declarations and proof nodes. Use for authoring Lean code, not certifying that the translation is faithful.
---

# Formalize in Lean

Choose statement translation or proof implementation according to the request. A translation-only request ends with the declaration and its correspondence to the original.

## Requirements

Preserve types, quantifier scopes and definitions. Do not weaken a conclusion or add a hypothesis to make a proof compile. Record an unresolved mismatch for independent review. A placeholder cannot count as a proof.

## Methods

Map ambiguous notation to definitions and test boundary examples. For implementation, use the reviewed statement and follow dependencies. Build relevant targets as work progresses. If the statement changes, seek renewed semantic review before relying on the proof.

## Evidence

Identify declarations, their source clauses or node IDs, build results and remaining gaps. Separate an unverified draft from a reviewed declaration. Use $audit-formalization for an independent check.

## Resources

For a translation see [the statement checklist](../../skills/formalize-math-statement/references/statement-formalization-checklist.md). For proof work see [implementation notes](../../skills/formalize-proof-dag/references/lean-implementation-checklist.md). For file mappings see [the trace guide](references/trace.md).
