<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/forge-dark.svg">
  <img src="assets/forge-light.svg" alt="ProofForge · K6" width="100%">
</picture>

# ProofForge

**Review changes to mathematical claims and check the evidence behind them.** Python tools run offline. An optional Codex plugin provides 14 research skills.

[简体中文](README.zh-CN.md) · [Review a revision](docs/revision-review.md) · [Lean audit](docs/lean-audit.md) · [Evaluation data](evaluation/results.json)

## What changes when “two” becomes “three”?

Color every edge of the complete graph on six vertices red or blue. Does every coloring contain at least **two** monochromatic triangles? What about **three**?

The header shows a counterexample to the second claim. The two shaded triangles share a vertical edge. Both have three solid edges of the same color. No other triangle has three matching edges.

From a reviewed checkout, use a Python 3.10+ virtual environment outside the repository. No model key, GPU or Lean installation is needed for this example.

~~~sh
python -m pip install -r requirements-dev.txt
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

The command checks all 32,768 labeled colorings. The minimum is **2**. Try the same command with `k6-3` in both paths. A separate checker validates the returned coloring, and the command exits 1 because the claim is false.

|Fixed target|Submitted claim|Result|
|---|---|---|
|At least 2|At least 2|PASS · exhaustive count|
|At least 3|At least 3|FAIL · 1,760 counterexamples|
|At least 1|At least 2|MISMATCH · the assignment changed, so the new claim remains unassessed|

[Run all three cases](docs/claim-review.md) · [Inspect the candidate coloring](tests/candidate.json)

## Review a proof revision

Suppose an assistant replaces the enumeration output after you review a proof. The theorem can still be true while its evidence has changed. ProofForge compares the submitted files against a reviewer-supplied baseline and traces the affected dependencies.

In the [worked example](docs/revision-review.md), replacing the output affects computation **C1** and theorem **T0**. Two independent lemmas and a separate branch stay outside the review set. The report shows the path `C1 → T0` alongside the result of recomputing the claim.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/flow-en-dark.svg">
  <img src="assets/flow-en-light.svg" alt="Revision review and separate Lean audit" width="100%">
</picture>

The review tool accepts one JSON graph with stable node IDs. It checks referenced files against the baseline and follows declared dependencies. A reviewer must confirm the mapping from prose to structured goals. A changed statement can require review even when the computation passes.

## What the offline evaluation measures

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/review-dark.svg">
  <img src="assets/review-light.svg" alt="55 → 15" width="100%">
</picture>

Across **12 constructed revisions** of a five-node graph, reviewing every node after any file change would flag 55 node instances. Following dependencies flagged 15, matching the expected sets with **0 missed and 0 extra**. These counts measure review scope. They do not estimate time saved or model accuracy.

|Check|Result on the 12 revisions|
|---|---|
|Schema and DAG validation|All 12 structurally valid|
|Target and evidence checks before replay|5 failed, 7 unresolved|
|With bounded replay|3 passed, 5 failed, 4 unresolved|

The [runner](evaluation/run.py) also evaluates six threshold cases separately. All samples are developer-authored regression cases from one graph family.

~~~sh
python evaluation/run.py
python -m unittest discover -s tests
~~~

## Check Lean proof dependencies

The [Lean audit](docs/lean-audit.md) builds two reviewed fixtures in fresh directories with Lean 4.32.0. It checks each declaration against an expected type and inspects transitive axiom dependencies.

|Declaration|Lake build|Observed dependency|Verdict|
|---|---|---|---|
|`even_square`|Pass|`propext`|PASS|
|`bad_release_theorem`|Pass|`sorryAx`|FAIL|
|`suspicious_theorem`|Pass|`magic`|FAIL|

~~~sh
python scripts/audit_lean.py --fixture even-square
~~~

Lean and Lake can execute code. Use a trusted checkout. The temporary directory provides a clean build, without sandboxing. The Lean examples are independent of the K6 computation.

## Use with Codex

The [14 skills](docs/mvp-usage.md) guide specification, falsification, proof planning, formalization and review. Codex chooses which tools to run. You can also run the checks directly from Python or CI.

With a Codex CLI that supports local marketplaces, run these commands from the clean checkout root. Keep credentials, virtual environments and private work outside the packaged directory.

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

Start a new task and ask Codex to inspect the Ramsey example using `$build-proof-dag`. Install Python dependencies in the environment that runs the scripts. Lean is optional and installed separately.

## Limits and project resources

Automatic counting covers K6 thresholds 1–3. The Lean audit is scoped to bundled examples. A check can return UNKNOWN when evidence is incomplete. Strict publication review stays blocked without independent approval.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Support](SUPPORT.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
