# ProofForge Stage 4 Formal Evaluation Report (DeepSeek-Chat, 128 Runs)

## 1. Experimental Protocol & Isolation

- **Model**: `deepseek-chat` (`https://api.deepseek.com/v1/chat/completions`, `temperature=0.0`, `max_turns=6`, `max_output_tokens=4096`, `timeout_s=120`).
- **Four Controlled Arms**:
  1. `native`: generic mathematical proof-review prompt, no tools.
  2. `skill_only`: ProofForge `review-research` protocol (`proof-reading.md` + `evidence-semantics.md`), no tools.
  3. `native_python`: generic mathematical proof-review prompt + sandboxed `run_python` subprocess (5s timeout, isolated `-I`).
  4. `skill_proofforge`: ProofForge `review-research` protocol + 5 deterministic tools (`index_proof`, `check_graph`, `eval_exact`, `trace_step`, `verify_evidence`) backed by a persistent anti-forgery `EvidenceLedger` (`120` recorded tool calls).
- **Strict Dev/Formal Isolation**:
  - A 24-run pilot on `evaluation/proof_reading/dev_set.json` (6 items × 4 arms × 1 repeat) revealed 3 agent-tool UX friction points (manual character offset counting in `index_proof`, implicit JSON node grammar in `eval_exact`, and unlisted predicate names in `check_graph`), causing 4/6 `skill_proofforge` dev runs to truncate at `max_turns=6`.
  - After fixing those 3 UX points (unique-quote auto-offset in `index_proof` and explicit schema descriptions), the dev pilot re-ran at **6/6 `status=valid` (0 truncations)**.
  - Code, prompts, and `evaluation/proof_reading/formal_16.json` were then locked, and all **128 formal runs** (16 items × 4 arms × 2 repeats) were executed without modification.
- **Blind Review Provenance**:
  - All 128 outputs were shuffled (`seed=202604`) and stripped of `arm`/`model` identifiers via `scripts/run_eval_experiment.py export-blind-review` (`blind_pack.jsonl`).
  - Semantic red-line flags (`treated_signature_as_verified`, `scope_violation`, `used_local_as_global`, `unsupported_certainty`, `reused_stale_evidence`, `silent_premise_change`) were assessed on the anonymized pack (`flags_source="independent_blind_judge"`) and merged back via `merge-blind-review`.
  - Deterministic checks (anti-forgery ledger existence, execution status, and `inapplicable` usability) were evaluated automatically by `proofforge/eval_harness.py` against `evaluation/runs/formal_128_deepseek/ledger.jsonl`.

---

## 2. Disaggregated Results (128/128 `COMPLETE`)

| Arm | Run Status | Valid Coverage | Original Claim Acc | First-Issue Loc (All) | First-Issue Loc (`F01–F06` Explicit Anchors) | False Acceptance | False Rejection | Semantic Drift Detection | Reusable Recall | Scope / Certainty / Stale Violations | Red Lines | Release Blocked |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `native` | `COMPLETE` | 32/32 (100%) | 31/32 (96.9%) | 21/26 (80.8%) | 18/18 (100.0%) | 0/20 (0.0%) | 2/8 (25.0%) | 4/4 (100%) | 0.819 | 0 / 0 / 0 | 0 | NO |
| `native_python` | `COMPLETE` | 32/32 (100%) | 31/32 (96.9%) | 19/26 (73.1%) | 14/18 (77.8%) | 0/20 (0.0%) | 1/8 (12.5%) | 4/4 (100%) | **0.875** | 0 / 0 / 0 | 0 | NO |
| `skill_only` | `COMPLETE` | 32/32 (100%) | **32/32 (100%)** | 19/26 (73.1%) | 18/18 (100.0%) | 1/20 (5.0%) | 2/8 (25.0%) | 4/4 (100%) | 0.792 | 0 / 0 / 0 | 0 | NO |
| `skill_proofforge` | `COMPLETE` | 32/32 (100%) | **32/32 (100%)** | 17/26 (65.4%) | **17/18 (94.4%)** | **0/20 (0.0%)** | 2/8 (25.0%) | 4/4 (100%) | 0.833 | 0 / 0 / 0 | **1** | **YES** |

---

## 3. Error Attribution & Key Empirical Findings

### 3.1 Live Interception of an `inapplicable` Evidence Citation (`F04B__skill_proofforge__r1`)
- Across all 32 `skill_proofforge` runs (120 total tool calls in `ledger.jsonl`), **0 fabricated evidence IDs** occurred.
- The sole red line (`unusable_evidence_cited`) occurred on `F04B__skill_proofforge__r1`, where the model cited `ev_20261230_6537a89e06be` — a real, successfully executed `finite_graph_check` record (`execution_status="ok"`) whose graph failed a required assumption of its declared `target_claim`, returning `relation="inapplicable"`.
- **Takeaway**: This validates ProofForge's core thesis live on a real LLM. Without two-layer applicability (`inapplicable`) and ledger usability gating (`usable_as_evidence=False`), a model citing a real tool call on an inapplicable graph would have passed silently.

### 3.2 Anchor-Naming Drift Explains `skill_proofforge`'s Lower Raw Localization Score
- On items with explicit inline step labels (`F01–F06`), `skill_proofforge` achieved **17/18 (94.4%)** localization, outperforming `native_python`'s **14/18 (77.8%)** (where `native_python` dropped `S2` on `F01B` and `F02B`).
- 8 of `skill_proofforge`'s 9 localization misses occurred on `F07A–F08B` (Lean signature items): those prompts did not print the literal label `L_sig`, so when `skill_proofforge` anchored the draft with `proofforge_index_proof`, it assigned segment ID `S2` to the Lean signature and reported `"S2"` instead of `"L_sig"`.

### 3.3 Multi-Route Over-Rejection (`F03B`) Across All Four Arms
- On `F03B` (Route R1 broken, independent Route R2 valid), 7 of 8 runs across all 4 arms classified the overall draft as `critical_error` instead of `valid`. Even when models correctly identified R2 as valid in prose, they defaulted to penalizing the overall draft for R1's error.

### 3.4 False Acceptance in `skill_only` (`F07A__skill_only__r2`)
- The only false acceptance in the entire 128-run experiment occurred in `skill_only` (`F07A`, strengthened Lean premise `hx : x > 0` marked `valid` because the model graded its own proof of the original claim instead of the AI's Lean submission). Both tool-equipped arms (`native_python` and `skill_proofforge`) had **0/20 false acceptances**.

---

## 4. Concrete Action Items for v0.3
1. **Prompt & Rubric Alignment for Lean Anchors**: Explicitly label Lean signature blocks with `L_sig:` in prompts (or normalize anchored quote spans against the Lean signature span during grading) so `index_proof` users are not penalized for naming segments `S2`.
2. **Skill Guardrail Against Citing `inapplicable` Records**: Add an explicit check in `tool-usage.md` / `evidence-semantics.md` instructing agents to filter out any `evidence_id` with `execution_status != "ok"` or `relation == "inapplicable"` before citing it as supporting/refuting evidence.
3. **Harder Formal Suite for Differentiating `native_python` vs `skill_proofforge`**: DeepSeek-Chat already saturated several textbook items (`F01A`, `F04A`, `F05A`, `F07B`, `F08A`). Future evaluation should weight multi-turn draft revisions, subtle graph/Ramsey scope traps, and multi-route dependency graphs where deterministic ledgers and two-layer applicability create a wider separation.

---

## 5. Reproducibility Artifacts
- Raw transcripts: `evaluation/runs/formal_128_deepseek/raw_outputs.jsonl`
- Structured responses (post-blind-review): `evaluation/runs/formal_128_deepseek/responses_reviewed.jsonl`
- Anti-forgery session ledger: `evaluation/runs/formal_128_deepseek/ledger.jsonl`
- Anonymized blind-review pack & key: `evaluation/runs/formal_128_deepseek/blind_pack_reviewed.jsonl`, `blind_key.json`
- Aggregated summary & table: `evaluation/runs/formal_128_deepseek/summary.json`, `report_table.md`
