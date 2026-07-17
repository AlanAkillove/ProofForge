# Lean Trust Checklist

This audit checks proof trust and reproducibility. It does not establish that the formal statement matches the original theorem.

## Static Checks

- Search for `sorry`, `admit`, `sorryAx`, `axiom`, `opaque`, `unsafe`, `extern`, `implemented_by`, `trustCompiler`, and `native_decide`.
- Review custom axioms and declarations that bypass kernels or depend on external generated code.
- Check theorem names against the formalization map and Proof DAG.

## Build Checks

- Record `lean --version`.
- Record `lake --version` when available.
- Record `lean-toolchain`, `lakefile.lean`, `lake-manifest.json`, and Mathlib revision when present.
- Run `lake build` for a project or `lean <file>` for standalone files when feasible.

## Axiom Checks

Run `#print axioms TheoremName` for every release theorem. Treat `sorryAx` as a critical failure. Treat standard axioms such as choice or propext according to the project's approved axiom policy.

## Stronger Independent Checks

For high-risk release claims, consider `lean4checker` or another independent checker if available. Record when it is not available.
