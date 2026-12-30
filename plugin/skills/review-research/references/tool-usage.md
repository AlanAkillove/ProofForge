# Tool Usage Guide

Use the deterministic ProofForge tools whenever a proof step makes a checkable finite-graph, exact-arithmetic, anchoring, or dependency-propagation claim. Never rely on mental arithmetic or intuition when a local tool can verify the object directly.

## Locating the CLI

From the ProofForge repository or installed plugin root:
```bash
python scripts/proof_reading.py --ledger /tmp/pf_session.jsonl <subcommand> <request.json | ->
```
Always pass the same `--ledger` path across a review session so `verify-evidence` can validate anti-forgery IDs and detect stale drafts. In QwenPaw, use the `proofforge_*` tools directly (the workspace ledger is managed automatically).

## Choosing the right tool

| Proof claim / task | CLI subcommand | QwenPaw tool | Key parameters |
|---|---|---|---|
| Anchor quotes and hash a draft | `index-proof` | `proofforge_index_proof` | `source_kind`, `file_path` (for `user_file`) or `text`, `segments` |
| Finite simple graph properties (connectivity, bridges, cut vertices, triangle cover) | `check-graph` | `proofforge_check_graph` | `operation`, `n`, `edges`, optional `delete_edge`, `delete_vertex`, `target_claim` |
| 2-colored complete graph / $K_6$ Ramsey bounds | `check-graph` | `proofforge_check_graph` | `operation`: `count_monochromatic_triangles` or `validate_k6_bound` |
| Exact integer/rational inequalities, powers, divisibility, odd parts | `eval-exact` | `proofforge_eval_exact` | `expr`, optional `target_claim: {"expected_bool": true\|false}` |
| AND/OR proof dependency & failure/missing-material propagation | `trace-step` | `proofforge_trace_step` | `target`, `claims` (with `status` and `material_status`), `routes` |
| Re-check recorded evidence against current draft/input/scope | `verify-evidence` | `proofforge_verify_evidence` | `evidence_id`, `expected_draft_sha256`, `expected_input_digest`, `expected_domain_kind`, `expected_claim_id` |

## Required discipline

1. **Always pass `target_claim` when claiming refutation**: Without `target_claim`, `check-graph` and `eval-exact` only compute Layer 1 properties (`applicability: "unassessed"`, `relation: "illustrates"` or `"separates_conditions"`). They will NOT endorse `relation: "refutes"` for an unspecified claim.
2. **Never self-declare high-trust source provenance**: Model-pasted text must use `source_kind: "model_copy"` (or `"model_summary"`). Use `"user_file"` only with a real `file_path` read directly by the runtime.
3. **Never pass conflicting parameters**: Operations reject unknown or conflicting keys (e.g. `validate_k6_bound` with `n != 6`, or `enumerate: true` together with `coloring`).
4. **Distinguish missing material from refutation in `trace-step`**: If a lemma is omitted from the provided draft, set `status: "unverified"` and `material_status: "missing"` — NEVER `status: "refuted"`.
5. **Never cite unusable evidence IDs**: Before citing any `evidence_id` as supporting or refuting evidence, confirm `execution_status == "ok"` and `relation != "inapplicable"`. Records that were rejected, errored, or marked `inapplicable` are diagnostic only and must not be cited as proof evidence.
