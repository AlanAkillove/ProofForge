---
name: audit-formalization
description: Independently compare an existing Lean declaration with its mathematical source, or inspect its build, axioms and proof dependencies.
---

# Audit formalization

Give separate findings for statement fidelity and proof trust. Mark any dimension you did not examine.

Compare the actual Lean type with the original clauses in both directions. Check domains, quantifier order, shared witnesses and boundary cases. Show a separating example when possible. A successful build alone cannot establish equivalence.

For proof trust, identify the declaration, toolchain, build outcome and transitive axioms. Distinguish imports, proof dependencies and the lemmas connecting the formal model to the paper. Cite the first unsupported link and its consequence.

## Optional references

Load [semantic review](references/meaning.md) when comparing a translation and [trust review](references/trust.md) when checking Lean evidence.
