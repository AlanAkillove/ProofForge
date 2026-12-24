---
name: audit-lean-project
description: Audit a Lean 4 project for proof completeness, trust boundaries, suspicious axioms, sorry/admit usage, toolchain reproducibility, and published theorem dependencies. Use when a Lean project or Lean files are claimed to verify an AI4Math result, especially before treating a proof as formally checked.
---

# Audit Lean Project

## Overview

Use this skill to audit Lean trust, not theorem meaning. It checks whether Lean accepted the proof under acceptable assumptions and reproducible tooling; use `$audit-formalization-fidelity` separately for statement fidelity.

## Minimum Checks

- Record Lean, Lake, Mathlib, and dependency versions.
- Run a clean build when the project is available and build time is reasonable.
- Search for `sorry`, `admit`, placeholders, `axiom`, `opaque`, `unsafe`, `extern`, and suspicious trusted paths.
- Run or request `#print axioms` for every published theorem.
- Block `sorryAx` unless the theorem is explicitly marked non-release.
- Identify use of `Classical.choice`, quotient soundness assumptions, `propext`, `funext`, or other approved-but-relevant axioms.
- Flag `Lean.trustCompiler`, native evaluation, compiler-trusted computation, or external generated constants.
- Check that theorem names match the formalization map and Proof DAG.
- Save machine-readable `audit-report`.

## Procedure

1. Run `scripts/scan_lean_project.py <lean-project-or-file>`.
2. If a Lake project exists, run `lake build` unless the user only asked for static review.
3. Add temporary audit commands such as `#print axioms MyTheorem` only in scratch files or clearly marked audit files.
4. Interpret results using `references/lean-trust-checklist.md`.
5. Return findings first, ordered by severity.

## Verdicts

- `pass`: clean build, no release theorem depends on unapproved trust, and reproducibility metadata is recorded.
- `conditional`: build or axiom checks are incomplete, but no critical issue was found.
- `fail`: release theorem uses `sorryAx`, unapproved axioms, hidden trust, or cannot be built under recorded versions.

Do not claim semantic correctness from this audit alone.

## ProofForge fixtures

For a reviewed ProofForge checkout, use the repository-level
`python scripts/audit_lean.py --fixture even-square` from the repository root.
Check the declaration and axiom results separately from the build exit code.
The lean-bad fixture must reject both sorryAx and magic. If the toolchain
is unavailable, report the check as unresolved. See docs/lean-audit.md.
