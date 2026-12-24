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

Use a clean, reviewed checkout. Run the following from its root in a Python
3.10+ virtual environment. The offline tools work without a Codex account.

~~~sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests
python evaluation/run.py
~~~

For the optional plugin, use a Codex CLI with plugin marketplace support.
The local marketplace packages the checkout root. Keep private material,
virtual environments and local build products outside this directory.

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

Start a new task after installation. Install Python dependencies in the
environment that runs the scripts. The plugin does not provision Lean.

## Quick Start

Compare the same K6 threshold against a fixed target and replay the count.

~~~sh
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

Expect 32,768 colorings, a minimum of two monochromatic triangles and
math_status PASS. This result covers only the structured claim.
Explore [counterexamples](docs/claim-review.md), [revision impact and evaluation](docs/revision-review.md)
or the [Lean 4.32.0 audit](docs/lean-audit.md).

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
- release inventory checks, regression tests and offline evaluation;
- Ramsey enumeration;
- Lean builds with positive and negative axiom checks.

Local validation commands are documented in [docs/mvp-usage.md](docs/mvp-usage.md).

## What ProofForge Is Not

- It is not an autonomous mathematician.
- It is not a replacement for human mathematical judgment.
- It is not proof that an informal theorem is true just because a Lean file builds.
- It does not turn finite computation into a general proof without explicit coverage.

## Roadmap

- Tighten JSON Schemas for nested audit and proof artifacts.
- Add richer examples from graph theory, combinatorics, and inequality proofs.
- Evaluate independent Lean checkers for additional reviewed targets.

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
