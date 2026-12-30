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

## AI proof reading, deterministic kernel & QwenPaw plugin (v0.2)

Beyond the seven Codex skills, ProofForge ships a zero-dependency Python verification kernel ([`proofforge/`](proofforge/)) and a self-contained [QwenPaw plugin](qwenpaw_plugin/proofforge/) (`qwenpaw==2.3.1.post1`) designed to catch AI proof errors without creating false trust:

- **Two-layer applicability (`finite_graph_check`, `eval_exact`)**: Separates deterministic property computation from structured `target_claim` applicability (`applicable` / `premise_not_satisfied` / `unassessed`). Cross-validated exhaustively against an independent union-find + triple-enumeration oracle on all **33,867** labeled simple graphs for $n=1\dots 6$ (0 mismatches).
- **Anti-forgery evidence ledger (`EvidenceLedger`)**: Separates `record_found`, `execution_successful`, `binding_status`, and `usable_as_evidence`; blocks rejected, stale (`STALE_DRAFT`), out-of-scope (`SCOPE_MISMATCH`), and `inapplicable` citations.
- **Provenance-verified anchoring (`index_proof`)**: Computes raw UTF-8 `draft_sha256` and Unicode offsets without letting callers self-declare `host_raw` or `user_file` trust.
- **Bipartite AND/OR dependency tracing (`trace_step`)**: Separates mathematical status (`valid`/`refuted`/`unverified`) from proof-material availability (`provided`/`missing`/`stale`) so omitted lemmas are never misclassified as refuted.

### Live multi-turn E2E transcripts (DeepSeek-Chat + ProofForge)

Full unedited transcripts and verifiable session ledger: [docs/demos/e2e-transcripts-deepseek.md](docs/demos/e2e-transcripts-deepseek.md) · [`e2e_ledger.jsonl`](docs/demos/e2e_ledger.jsonl).

| Demo | Proof Trap / Follow-up | ProofForge Verification & Guardrail |
|---|---|---|
| [Demo 1: Case D Dumbbell & Cross-Edge](docs/demos/e2e-transcripts-deepseek.md#demo-1-case-d) | AI lifts vertex triangle cover ($P_V$) to edge triangle cover ($P_E$); user adds cross-edge `(1,4)` | Two-layer `check_graph` refutation + `trace_step` preserves `L3` + `verify_evidence` catches `STALE_DRAFT` |
| [Demo 2: Case A $K_6$ Local vs Global](docs/demos/e2e-transcripts-deepseek.md#demo-2-case-a) | Star coloring refutes vertex-0 step `S2` but not whole-graph $K_6 \ge 2$ bound | `verify_evidence` blocks `SCOPE_MISMATCH` + `validate_k6_bound` exhausts all 32,768 colorings |
| [Demo 3: Lean Fidelity + Theta Missing Lemma](docs/demos/e2e-transcripts-deepseek.md#demo-3-lean-theta) | Unbuilt Lean signature vs Mathlib `Connected`; Theta bridge omits `ncard_le_three_of_connected` | Separates fidelity vs trust + `trace_step` flags `blocked_missing_material` (not `refuted`) |

## Evidence behind the design

- **Stage 4 128-run DeepSeek evaluation.** On 16 isolated benchmark items × 4 arms (`native`, `skill_only`, `native_python`, `skill_proofforge`) × 2 repeats, all 4 arms achieved **32/32 (100%) `COMPLETE`** coverage with anonymized blind review. `skill_proofforge` achieved **32/32 (100%)** original-claim accuracy, **0/20** false acceptances, **17/18 (94.4%)** localization on explicit-anchor items (vs `native_python`'s 14/18), and live-intercepted a real `inapplicable` evidence citation (`unusable_evidence_cited`). See [docs/product/eval-report-deepseek-formal-128.md](docs/product/eval-report-deepseek-formal-128.md).
- **Revision checks.** Across eleven edits to a five-node graph, following dependencies flagged 15 nodes for review out of 55 possible reviews. [Reproduce the fixed cases](evaluation/) with `python evaluation/run.py`.
- **Model experiments.** In [27 Lean sessions](experiments/REPEAT.md), flexible guidance and a prescribed sequence each produced nine accepted proofs. Flexible guidance used 22 turns versus 37. The unguided group used the fewest tokens. These are three tasks repeated three times per condition.
- **Real project.** The [Theta study](experiments/THETA_PAIR.md) tests how a classification theorem can still compile after a lemma connecting its model to a graph has been removed. That project uses Lean 4.31.0.

## Repository guide

| Directory | Contents |
|---|---|
| [proofforge](proofforge/) · [qwenpaw_plugin/proofforge](qwenpaw_plugin/proofforge/) | Zero-dependency verification kernel and self-contained QwenPaw SDK plugin |
| [plugin/skills](plugin/skills/) · [scripts](scripts/) | Active Codex skills, CLI tools (`proof_reading.py`), and 4-arm eval runner (`run_eval_experiment.py`) |
| [examples](examples/) · [demo](demo/) | Research projects (including self-contained Lean 4 [`triangle-bridge`](examples/triangle-bridge/)) and review inputs |
| [schemas](schemas/) · [skills](skills/) | Record formats, original templates and compatibility scripts |
| [evaluation](evaluation/) · [experiments](experiments/) | Isolated dev/formal proof-reading benchmarks, 128-run DeepSeek artifacts, and historical replays |
| [docs](docs/) · [tests](tests/) | Guides, E2E transcripts, eval reports, and 136+ regression tests |

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Support](SUPPORT.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)
