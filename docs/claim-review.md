# Reviewing a K6 claim (development preview)

Run from a trusted checkout with the development dependencies installed.
The reviewer supplies the target independently of the submission. Separate
directories alone do not authenticate it. Never use a submitter-controlled
checkout as the trusted checker in a privileged workflow.

~~~sh
python scripts/review_claim.py --target demo/targets/k6-1.json --project demo/submissions/k6-2 --node T0
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
python scripts/review_claim.py --target demo/targets/k6-3.json --project demo/submissions/k6-3 --node T0 --recompute
~~~

1. Exit 1. The submitted threshold differs from the assigned threshold.
2. Exit 0. Counting all 32,768 labeled two-colorings establishes the structured
   lower bound of two monochromatic triangles. Publication remains unconfirmed.
3. Exit 1. Exactly 1,760 colorings fall below three. Inspect candidate_witness,
   a list of edges with zero-based endpoints and binary colors. The independent
   checker confirms the witness (PASS), refuting the claim (FAIL). If a
   generated witness fails validation the claim stays UNKNOWN (exit 2).

Use the demo JSON as the input contract. The trusted reviewer must confirm
that the structured goal represents the statement and assumptions. Text edits
alone require review. Optional evidence has path (relative to the submission)
and sha256 (raw file bytes). Put the same binding in the trusted target to
enforce it. Matching bytes do not establish truth.

This command checks one claim.json. For automatic impact analysis see the [revision guide](revision-review.md). It does not import existing DAGs, propagate
changes, authenticate approvals or execute commands from submissions.

## Bundle migration

~~~sh
python skills/audit-math-release/scripts/check_release_bundle.py examples/even-square --inventory --license-file LICENSE
python -m unittest discover -s tests
~~~

Inventory checks filenames and reported audit verdicts. Its pass does not
authorize release. Strict mode returns 1 for rejection or critical omissions
and 2 for unconfirmed readiness. There is no trusted approval provider yet.
Read release_status even if the legacy inventory verdict says pass. Routing
requires the orchestrator and release audit skills from the same checkout.

## Checking the impact of an edit

~~~sh
python skills/build-proof-dag/scripts/validate_proof_dag.py examples/ramsey-r33/artifacts/proof-dag.yaml --changed C1
~~~

The affected nodes are C1 and T0. Repeat --changed for additional IDs.
The caller identifies changes. An affected node needs review, which does
not imply its statement is false. Invalid graphs and unknown IDs produce
no impact result. This command does not edit the DAG.
