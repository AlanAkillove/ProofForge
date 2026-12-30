<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/forge-dark.svg">
  <img src="assets/forge-light.svg" alt="ProofForge · K6" width="100%">
</picture>

# ProofForge

[简体中文](README.zh-CN.md) · [Skills](docs/skills-v2.md) · [Experiments](experiments/README.md) · [Changelog](CHANGELOG.md)

ProofForge helps you develop a mathematical argument and check what still holds when it changes. Seven Codex skills cover the work from stating a conjecture to reviewing a paper. Local Python tools trace dependencies, rerun a finite calculation and inspect Lean proofs.

## Try a claim in two commands

Color every edge between six points red or blue. How many triangles must have three edges of the same color? The drawing above has exactly two. That rules out a guarantee of three. To see whether every coloring has at least two, run the following from the repository root with Python 3.10 or later. No API key or Lean installation is needed.

~~~sh
python -m pip install -r requirements-dev.txt
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

The checker reports `checked: 32768`, `minimum: 2` and `math_status: PASS`. There are 15 edges and two choices per edge. The enumeration covers every labeled coloring, and the drawing attains the lower bound.

Change both occurrences of `k6-2` to `k6-3`. Now 1,760 colorings violate the claim. The command exits with code 1. [Inspect a counterexample or try a mismatched target](docs/claim-review.md).

## What changes when a proof changes?

The [revision example](docs/revision-review.md) replaces the computation recorded as `C1`. ProofForge follows the path `C1 → T0` to flag the theorem that used it. A fresh calculation can still give the same answer. The report tells the reviewer which evidence changed and which conclusions use it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/flow-en-dark.svg">
  <img src="assets/flow-en-light.svg" alt="Revision review and Lean audit" width="100%">
</picture>

In the [even-square project](examples/even-square/), you can follow a statement through its lemmas to Lean. From a trusted checkout with Lean 4.32.0 and Lake available, run `python scripts/audit_lean.py --fixture even-square`. The [Lean guide](docs/lean-audit.md) shows how to inspect the declaration and its axioms. Checking that the declaration expresses the original claim takes a separate comparison.

## Use ProofForge in Codex

With a Codex CLI that supports local marketplaces, run these commands from a clean checkout. The installer copies the repository, so keep private files and virtual environments outside it.

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

Start a new task and try “Use `$proof-forge:develop-proof` to trace what depends on C1 in demo/revisions/base.”

| If you need to… | Choose |
|---|---|
| Pin down quantifiers and boundary cases | `define-problem` |
| Check a theorem against its source | `verify-literature` |
| Find or independently check a witness | `find-counterexamples` |
| Compare strategies, prove a lemma or trace a revision | `develop-proof` |
| Translate a statement or repair a Lean proof | `formalize-lean` |
| Compare a Lean declaration with the mathematics or inspect its dependencies | `audit-formalization` |
| Review a proof, manuscript or release | `review-research` |

For an existing project, try `python scripts/project_status.py examples/even-square`. The [migration guide](docs/skills-v2.md) maps the original fourteen entry points to seven skills and this command.

## Evidence behind the design

- **Revision checks.** Across eleven edits to a five-node graph, following dependencies flagged 15 nodes for review out of 55 possible reviews. [Reproduce the fixed cases](evaluation/) with `python evaluation/run.py`.
- **Model experiments.** In [27 Lean sessions](experiments/REPEAT.md), flexible guidance and a prescribed sequence each produced nine accepted proofs. Flexible guidance used 22 turns versus 37. The unguided group used the fewest tokens. These are three tasks repeated three times per condition.
- **Real project.** The [Theta study](experiments/THETA_PAIR.md) tests how a classification theorem can still compile after a lemma connecting its model to a graph has been removed. That project uses Lean 4.31.0.

The experiments used earlier skill text. [Design decisions](docs/skill-decisions.md) explain what changed for 0.2.0-rc.3 and which questions remain open.

## Repository guide

| Directory | Contents |
|---|---|
| [plugin/skills](plugin/skills/) · [scripts](scripts/) | Active Codex skills and local commands |
| [examples](examples/) · [demo](demo/) | Research projects and small inputs for the review commands |
| [schemas](schemas/) · [skills](skills/) | Record formats, original templates and compatibility scripts |
| [evaluation](evaluation/) · [experiments](experiments/) | Deterministic checks and model studies with replay data |
| [docs](docs/) · [tests](tests/) | Guides and regression tests |

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Support](SUPPORT.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)
