---
name: find-counterexamples
description: Search for a counterexample to a precise mathematical statement or validate a proposed witness. Use when testing a claim, not when auditing the logic of a supplied proof.
---

# Find counterexamples

Try to refute the exact statement. Choose a search method appropriate to its structure and the available budget.

## Requirements

Check every hypothesis and the failed conclusion on the same witness. Reject malformed candidates. A timeout, an invalid candidate or a failed search cannot establish the original claim. Stop claiming the universal result once a valid counterexample is known.

## Methods

Try small, extremal or degenerate objects, symmetry reductions or exact enumeration. A relaxed problem may suggest a witness, but recheck it in the original domain. Where possible use a second calculation that does not reuse the search predicate.

## Evidence

Show a reproducible witness and the decisive calculation, or report the tested domain and remaining uncertainty. Record seeds and commands for computational searches. State why any claimed exhaustive coverage is complete.

## Resources

For persistent records use [the search report](../../skills/falsify-math-claim/references/falsification-report-template.yaml). For the bundled K6 task only, see [the independent checker](../../scripts/witness.py) and [the review command](../../scripts/review_claim.py).
