# Changelog

All notable changes to ProofForge will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project aims to follow semantic versioning once public releases begin.

## [Unreleased]

### 0.2.0

- Add zero-dependency deterministic proof-reading core (`proofforge/`): `index_proof`, `finite_graph_check`, `eval_exact`, `trace_step`, and `EvidenceLedger`.
- Enforce two-layer applicability (`target_claim` -> `applicable` / `premise_not_satisfied` / `unassessed`), strict per-operation parameter whitelists, and 2.0s wall-clock deadlines in `finite_graph_check` and `eval_exact`.
- Separate ledger `record_found`, `execution_successful`, `binding_status`, and `usable_as_evidence`; reject failed, stale, out-of-scope, and `inapplicable` evidence citations.
- Enforce provenance trust in `index_proof` (downgrading unconfirmed `host_raw`/`user_file` claims to `unverified`, plus unique-quote auto-offset calculation).
- Separate mathematical status from proof-material availability (`material_status`) in `trace_step` and require explicit justification for zero-premise valid routes.
- Add self-contained QwenPaw public SDK plugin (`qwenpaw_plugin/proofforge/`) with quote-redacted capped ledger storage, `proofforge_clear_ledger`, and dedicated `qwenpaw-plugin` CI (`qwenpaw==2.3.1.post1`).
- Add self-contained Lean 4 `examples/triangle-bridge/Statements.lean` fixture (verified live in CI) and independent exhaustive cross-validation across all 33,867 labeled simple graphs ($n=1\dots 6$).
- Complete Stage 4 128-run DeepSeek-Chat 4-arm controlled evaluation (`docs/product/eval-report-deepseek-formal-128.md`) with anonymized blind review and 3 live multi-turn E2E transcripts (`docs/demos/e2e-transcripts-deepseek.md`).

### 0.2.0-rc.3

- Move the seven active skills into `plugin/skills/`, shorten their instructions
  and keep the original helper paths available for existing projects.
- Preserve the RC2 text used in model comparisons under `experiments/fixtures/rc2/`.
- Reorganize the English and Chinese guides around reproducible examples.

- Freeze and replay a three-task Lean repeat study with 27 sessions,
  linked proof repairs and per-turn usage records.

- Compare autonomous and ordered guidance on Theta proofs, module repairs
  and rank-domain audits. Replay the original and revised Lean filters.

- Accept complete unwrapped Theta answers, retain strict replay, and add
  paired graph audits with a wording control and Lean project checks.

- Add a pinned Theta research pilot with bounded file access, integer search,
  Lean 4.31.0 proof checks and offline replay of 12 DeepSeek sessions.

### 0.2.0-rc.2

- Consolidate fourteen entry points into seven skills and a project status
  command. Preserve the original helper paths and research records.
- Add a five-condition skill text comparison with offline replay and grading.

- Add 12 paired proof audits, four Lean declarations and two open proof
  exercises. Report error localization, false acceptance and false rejection.

- Add 48 paper-inspired cases in 24 contrast pairs with local verification,
  separate development and holdout suites, and pair-level reporting.

- Add a local pilot for comparing optional and mandatory guidance on 16 math
  review tasks. Offline runs make no API requests.

- Refresh all 14 skill descriptions and prompts. Document the research workflow,
  helper scripts and how to evaluate skill selection in a fresh session.
- Pause on unfinished counterexample screens and unresolved lemma certificates.
  Review statement fidelity before Lean implementation and resolve audit issues
  before drafting a manuscript.
- Test template fields with sample inputs, local skill links, draft generators
  and route scoring.

### 0.2.0-rc.1

- Add a local Codex marketplace and self-contained installation commands.
- Stop routing when a counterexample is reported. Reject conflicting audit
  files, duplicate verdict keys, mismatched audit projects and failed critical checks.
- Separate inventory_verdict from the strict release verdict. Independent
  approval is still unavailable, so strict mode cannot authorize publication.
- Reject duplicate artifact IDs within one project and zero-check runs.

### 0.2.0-dev.5

- Add [Lean fixture audits](docs/lean-audit.md) with clean Lake builds, type
  checks, transitive axiom policy and SHA-256 input records.
- Exercise a valid theorem, rejected axioms and a mismatched target in CI.

### 0.2.0-dev.4

- Compare fixed-node JSON proof revisions, check referenced evidence bytes
  and show a downstream path. See the [replay guide](docs/revision-review.md).
- Run 12 revision cases and six threshold cases offline in CI.
- Return UNKNOWN for missing standalone targets or partial searches without a witness.

### 0.2.0-dev.3

- Check K6 counterexamples independently before reporting a refutation.
  The threshold-three replay now exits 1 for a verified counterexample.
  An invalid witness leaves the claim unresolved (exit 2).

### 0.2.0-dev.2

- Add repeatable --changed ID to the DAG validator. Report affected nodes in input order and root impact.
- Use iterative cycle and reachability checks for long dependency chains.

### 0.2.0-dev.1

- Add [claim review](docs/claim-review.md) for K6 targets, evidence digests and exact counts.
- Reject empty inputs and malformed artifact types.
- Share release checks with routing. Strict mode now blocks unconfirmed approval (exit 2).
  Use --inventory and --license-file for completeness checks with a shared license.
- Run regression tests in CI. Existing artifact schema version 0.1 remains unchanged.

## [0.1.0] - 2026-07-18

### Added

- Initial Codex plugin manifest.
- Fourteen AI4Math workflow skills.
- Installation prompts for asking Codex to install the plugin from GitHub.
- JSON Schemas for core AI4Math artifact types.
- Repository-level validators for skills, artifacts, and plugin metadata.
- GitHub Actions CI workflow.
- Buildable Lean/Lake `even-square` smoke-test fixture.
- Ramsey `R(3,3) <= 6` finite-combinatorics example with exhaustive counterexample search.
- English and Chinese README files.
- Contribution, security, support, and community health documentation.

### Changed

- Project name selected: ProofForge.
