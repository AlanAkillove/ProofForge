# Reviewing a changed proof

A reviewer needs to know which parts of a proof to revisit when someone
edits an assumption or replaces an experiment. This preview compares two
directories, checks evidence bytes and traces changes to their users.
It never runs a command from a submission.

## Try an evidence replacement

Use a trusted checkout with requirements-dev.txt installed. From the repository
root, copy the fixture to a fresh temporary directory. In PowerShell run

~~~powershell
$case = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
Copy-Item demo/revisions/base $case -Recurse
python scripts/review_revision.py --baseline demo/revisions/base --project $case --recompute
Set-Content (Join-Path $case enumeration.txt) "changed"
python scripts/review_revision.py --baseline demo/revisions/base --project $case --recompute
~~~

The first command passes the revision check. The second exits 1 and reports
C1 → T0. The K6 goal still passes independent enumeration. The changed
record fails the evidence check. Restoring the original bytes clears the
finding. Neither result authorizes publication.

## Input and interpretation

Each directory contains claim.json, proof-dag.json and the files referenced
by verification.evidence, expressed as project-relative path strings.
The trusted baseline must be supplied separately from the candidate. Only
use immutable local inputs and a trusted reviewer checkout. The tool compares
file contents, without authenticating who produced them. Each JSON input
and referenced evidence file is limited to one million bytes.

The [fixture](../demo/revisions/base) adapts the Ramsey example with a
matched structured goal, a text record of the original enumeration and a
detached lemma S for testing. Convert legacy YAML into reviewed JSON and
check the root text, assumptions, definitions and required checks manually
before using it as a baseline. This preview compares one graph with stable
node IDs. Added or removed nodes require manual reconciliation. Do not use
an unreviewed export as a trusted target.

- Exit 0 means the fixed root passed replay and no relevant change blocks
  this revision. Read affected_nodes for changes outside the root.
- Exit 1 covers invalid input, a changed assignment, broken evidence or
  review requirements, and verified counterexamples. Inspect the nested
  claim_review for the mathematical assessment when available.
- Exit 2 means further review is necessary. Without --recompute the command
  checks changes but cannot grant a mathematical pass.
- impact_path is one shortest path to the root. Changes to creator and
  timestamp are reported as provenance changes only. All other node fields
  are compared conservatively. The comparator cannot infer semantic
  equivalence of edited prose. Release approval remains a separate decision.

## Offline evaluation

~~~sh
python evaluation/run.py --output results.json
python -m unittest discover -s tests
~~~

Expected labels are in [revisions.json](../evaluation/revisions.json) and
[claims.json](../evaluation/claims.json). The runner makes temporary copies,
mutates them and reports each outcome. A mismatch exits nonzero.
[Example report](../evaluation/results.json)

|Check on 12 revision cases|Observed result|
|---|---|
|Schema only|12 structurally valid|
|Schema plus graph|12 structurally valid|
|Target and evidence comparison before replay|5 FAIL, 7 UNKNOWN|
|After bounded K6 replay|3 PASS, 5 FAIL, 4 UNKNOWN|

These inputs deliberately preserve graph structure. Structural validity
does not authorize acceptance. Revision decisions matched the three
expected passes and nine expected blocks, including four unresolved cases.
In a separate six-case threshold suite, two passed, three failed and one
unsupported goal remained unresolved. A target mismatch can fail the
assignment while the candidate's mathematical truth remains unknown.

|Review policy|Node reviews|Extra|Missed|
|---|---:|---:|---:|
|Revisit all five nodes on any tracked file change|55|40|0|
|Compare inputs and follow declared dependencies|15|0|0|

Count each node once per case. Extra and missed counts are set differences
against the expected affected nodes. Eleven changed snapshots and one
unchanged control yield 55 whole-graph reviews. This comparison measures
suggested review scope, not elapsed time or saved labor. Both policies
operate on the same files. Only the selection of nodes differs.

These are developer-authored regression cases on one graph family. They
are not a hidden benchmark, a human review study, or an estimate of model
accuracy. The evaluator and expectations were developed together. A second
independently labeled domain is needed before generalizing the results.
