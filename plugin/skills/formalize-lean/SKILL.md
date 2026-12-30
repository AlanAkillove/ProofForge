---
name: formalize-lean
description: Translate mathematics into Lean 4, implement a proof or repair a failing declaration while preserving its intended statement.
---

# Formalize in Lean

Preserve types, hypotheses, quantifier order and the conclusion. For translation alone, give the declaration and explain how it represents the source. Flag any mismatch for independent review.

For implementation or repair, choose the files and checks that help resolve the goal. Preserve a working proof while exploring alternatives. Verify the final code against the intended toolchain when available. Report the declaration, build outcome and any placeholders or unchecked dependencies. Use $audit-formalization for a separate review.

## Optional references

For a translation see [the statement checklist](../../../skills/formalize-math-statement/references/statement-formalization-checklist.md). For proof work see [implementation notes](../../../skills/formalize-proof-dag/references/lean-implementation-checklist.md). For file mappings see [the trace guide](references/trace.md).
