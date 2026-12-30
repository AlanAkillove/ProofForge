# Lean fixture audits

Run from a reviewed checkout. Use Lean 4.32.0 with Lake on PATH, or append
--bin-dir followed by the absolute directory containing both executables.
An Elan proxy may download the pinned version. No Mathlib checkout is needed.

~~~sh
python scripts/audit_lean.py --fixture even-square
python scripts/audit_lean.py --fixture lean-bad
~~~

The second command is expected to exit 1. Check the declarations field,
not just the exit code.

|Declaration|Expected type or meaning|Axioms observed on Lean 4.32.0|Policy|
|---|---|---|---|
|even_square|For every integer, an even input has an even square|propext|PASS|
|bad_release_theorem|True|sorryAx|FAIL|
|suspicious_theorem|False|magic|FAIL|

Both Lake builds succeed. In a fresh temporary directory the runner copies
only the selected source as Statements.lean and the pinned Lake configuration.
It imports the built module in a generated Audit.lean and assigns each named
declaration to an independently specified type. For even_square this unfolds
evenness to an integer witness on each side. Lean checks the assignment.
The runner then reads Lean's transitive dependencies from #print axioms.

The allowlist contains propext, Classical.choice and Quot.sound. The JSON
report records the target types, input hashes (including the generated probe),
tool versions, per-step exit codes, output tails, and rejected dependencies.
Hashes describe the bytes tested. They do not authenticate a checkout.

|Exit|Meaning|
|---|---|
|0 PASS|The checked declarations matched their targets under the configured policy.|
|1 FAIL|Build, type check or axiom policy failed. Inspect the failing stage.|
|2 UNKNOWN|Missing or incompatible toolchain, or inconclusive axiom output.|
|3 ERROR|Runner I/O failure or timeout (120 seconds per command).|

To run all live tests in PowerShell with the pinned tools on PATH:

~~~powershell
$env:PROOFFORGE_TEST_LEAN = '1'
python -m unittest discover -s tests -p test_lean_audit.py -v
~~~

The negative tests require the two exact rejected dependencies. A separate
control keeps the same proof and deliberately changes its expected type to
True. The build must succeed and the assignment must fail.

## Scope

This is a check of two known repository fixtures. Lake configuration and
Lean code can execute programs. A temporary build directory isolates caches
but provides no security sandbox. Do not run against unreviewed code.
The CLI accepts no submission-specified commands or declaration names.
It uses the pinned Lean output format and trusts the local compiler.
A pass does not certify natural-language fidelity, other DAG nodes, the
Ramsey example, or eligibility for publication. The separate Python trace
and source scanners remain structural checks.
