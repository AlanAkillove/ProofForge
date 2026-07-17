# ProofForge

Artifact-gated AI4Math workflows for Codex.

ProofForge is a Codex plugin and skill suite for AI-assisted mathematical research. It does not treat a language model as a source of truth. Instead, it turns mathematical work into versioned artifacts: problem contracts, falsification reports, proof routes, Proof DAGs, lemma certificates, Lean traces, audits, and release bundles.

Chinese documentation: [README.zh-CN.md](README.zh-CN.md)

## Why ProofForge?

Modern AI systems are useful at mathematical search: proposing routes, writing small programs, finding examples, and organizing proof attempts. They are not reliable enough to be the final verifier of their own claims. ProofForge is built around that boundary.

The workflow is:

```text
specify -> literature -> falsify -> explore -> select
-> Proof DAG -> prove node -> formalize statement -> formalize DAG
-> fidelity audit -> Lean audit -> manuscript -> release audit
```

The result is not just a chat transcript. Each stage leaves behind an inspectable artifact that another agent, a human reviewer, or a CI check can validate.

## Features

- 14 Codex skills covering the AI4Math research loop.
- Artifact schemas for problem contracts, falsification reports, Proof DAGs, Lean traces, audits, and more.
- CI-ready validation scripts for skills, artifacts, Proof DAGs, plugin metadata, and release bundles.
- A buildable Lean/Lake smoke-test project.
- A finite-combinatorics example for counterexample search.
- MIT-licensed Codex plugin manifest.

## Skills

| Stage | Skill |
|---|---|
| Orchestration | `ai4math-orchestrate` |
| Specification | `specify-math-problem` |
| Literature | `map-math-literature` |
| Falsification | `falsify-math-claim` |
| Route search | `explore-proof-routes` |
| Strategy choice | `select-proof-strategy` |
| Proof engineering | `build-proof-dag`, `prove-proof-node` |
| Lean formalization | `formalize-math-statement`, `formalize-proof-dag` |
| Audits | `audit-formalization-fidelity`, `audit-lean-project`, `audit-math-release` |
| Writing | `write-math-manuscript` |

## Repository Layout

```text
.codex-plugin/        Codex plugin manifest
.github/workflows/    CI checks
docs/                 User-facing usage notes
examples/             Runnable examples and artifacts
schemas/              JSON Schemas for AI4Math artifacts
scripts/              Repository-level validators
skills/               Codex skills
```

## Installation

If you are using Codex, the easiest path is to ask Codex to install the plugin from GitHub:

```text
Install the Codex plugin from https://github.com/AlanAkillove/ProofForge
```

If you want Codex to inspect first and then install:

```text
Please review https://github.com/AlanAkillove/ProofForge and install it as a local Codex plugin if it is valid.
```

After installation, start a new Codex task so the new skills are loaded.

For manual development, clone the repository and run the checks below.

## Quick Start

Install development dependencies:

```powershell
py -3.10 -m pip install -r requirements-dev.txt
```

Run core checks:

```powershell
py -3.10 scripts\validate_skills.py skills
py -3.10 scripts\validate_artifacts.py examples
py -3.10 scripts\validate_plugin_manifest.py .codex-plugin\plugin.json
```

Build the Lean fixture:

```powershell
cd examples\even-square\lean
lake build
```

Run the Ramsey counterexample search:

```powershell
py -3.10 examples\ramsey-r33\experiments\enumerate_colorings.py
```

Expected Ramsey output includes:

```text
colorings_checked=32768
counterexamples=0
```

## Examples

- `examples/even-square`: complete release-bundle smoke test with a buildable Lean/Lake fixture.
- `examples/ramsey-r33`: partial finite-combinatorics example for the statement `R(3,3) <= 6`, including exhaustive search over `2^15` edge colorings and a Proof DAG.
- `examples/lean-bad`: intentionally bad Lean fixture used to test detection of `sorry` and custom axioms.

## Validation

The GitHub Actions workflow runs:

- skill packaging validation;
- plugin manifest validation;
- artifact schema validation;
- Proof DAG checks;
- formalization map and Lean trace checks;
- release bundle checks;
- Ramsey enumeration;
- Lean/Lake build for the smoke-test fixture.

Local validation commands are documented in [docs/mvp-usage.md](docs/mvp-usage.md).

## What ProofForge Is Not

- It is not an autonomous mathematician.
- It is not a replacement for human mathematical judgment.
- It is not proof that an informal theorem is true just because a Lean file builds.
- It does not turn finite computation into a general proof without explicit coverage.

## Roadmap

- Tighten JSON Schemas for nested audit and proof artifacts.
- Add richer examples from graph theory, combinatorics, and inequality proofs.
- Add installation instructions once Codex plugin distribution stabilizes.
- Add stronger Lean audit support, including `#print axioms` workflows and optional independent checkers.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

Useful contribution areas:

- new AI4Math skills;
- stronger validators and schemas;
- realistic examples with reproducible experiments;
- Lean/mathlib fixtures;
- documentation improvements.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## Security

Please report security issues using [SECURITY.md](SECURITY.md).

## Code of Conduct

This project follows [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

MIT. See [LICENSE](LICENSE).
