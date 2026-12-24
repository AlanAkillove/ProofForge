---
name: audit-formalization
description: Compare a Lean statement with the original mathematics, inspect a Lean build or audit theorem dependencies. Use for independent review of existing Lean material.
---

# Audit formalization

Determine which review was requested. Keep statement fidelity and proof trust as separate verdicts even when both are requested.

## Requirements

Compare the actual source and target without relying on the author’s assurance. Compilation cannot establish correspondence. A matching statement cannot establish proof completeness. Mark unexamined dimensions as unchecked. Never certify a changed goal by silently editing it.

## Methods

For meaning, compare hypotheses and conclusions separately in both directions. Track domains, empty cases and whether witnesses must be shared. Try a separating example. For trust, inspect the exact declaration, build and transitive axioms under the specified toolchain.

## Evidence

Report the first unsupported correspondence or dependency and its effect. Cite the clause, declaration or log. State what was checked, what failed and what remains unknown.

## Resources

Load [semantic review](references/meaning.md) when comparing a translation and [trust review](references/trust.md) when checking Lean evidence.
