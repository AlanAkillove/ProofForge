---
name: develop-proof
description: Plan or compare proof strategies, prove a specified lemma, build a dependency graph or trace the impact of a revision. Use for proof development rather than independent review.
---

# Develop a proof

Match the requested scope. A short proof can stand alone. Choose among exploring, comparing, proving a lemma and tracing a revision. Do not advance to another task without a reason.

## Requirements

Keep the target fixed. If a step needs an extra assumption or dependency, name it and leave the result conditional. Do not silently fix a changed statement. A dependency path signals a need to review a result, not that it is false.

## Methods

For exploration, offer distinct mechanisms only when useful. Compare supplied routes by their bottlenecks and a discriminating test. Treat missing costs as unknown. For a local proof, check the dependencies actually used. For a revision, follow downstream uses while keeping identifiers stable.

## Evidence

Return the requested proof, comparison or impact paths. Distinguish proved steps from conjectures, computations and dependencies still awaiting verification.

## Resources

Load [route guidance](references/routes.md) for strategy work or [graph and lemma guidance](references/graph.md) for file-based work.
