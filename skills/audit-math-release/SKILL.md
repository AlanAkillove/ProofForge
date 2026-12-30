---
name: audit-math-release
description: Use when asked to review a proposed publication or repository release for missing evidence and unsupported claims.
---

# Audit Math Release

## Overview

Use this skill as the final gate. It should look for reasons not to release yet and should not repair the project silently.

## Procedure

1. Inspect the project artifact directory and manuscript.
2. Run `scripts/check_release_bundle.py <project-dir>`.
3. Compare the manuscript's main claims against the problem contract and evidence artifacts.
4. Verify every cited novelty or priority claim against the literature ledger.
5. Confirm Proof DAG closure and lemma certificates for released claims.
6. Confirm formalization fidelity audit and Lean trust audit status when Lean evidence is claimed.
7. Confirm computational claims include code, command, environment, seeds, and coverage limits.
8. Confirm AI contribution disclosure and repository license.
9. Produce `release-audit.yaml` with verdict `pass`, `conditional`, or `fail`.

## Critical Failures

- Main theorem statement changed without an approved contract version.
- A released theorem depends on a rejected or unproved critical lemma.
- Manuscript claims Lean verification without passing Lean trust audit.
- Manuscript claims formal proof of the original problem without fidelity audit.
- Novelty claim lacks source-backed literature support.
- Computation-dependent claim lacks reproducibility details.
- AI assistance or verification status is materially misrepresented.

## Output

Use `references/release-audit-template.yaml`. Report findings first, grouped by severity, then give a release verdict and required fixes.
Treat --inventory as a completeness check only. Use release_status for publication decisions. UNKNOWN blocks release.

## Review guidance

Check that the cited sources and audit logs still refer to the revision being released. Request a fresh check for any changed statement or computation.
