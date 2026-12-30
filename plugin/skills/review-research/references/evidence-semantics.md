# Evidence Semantics and Applicability

ProofForge separates **computational execution** from **mathematical applicability** so that a correct computation on the wrong object or stale draft never becomes false certainty.

## 1. Two-layer applicability (`check-graph` and `eval-exact`)

- **Layer 1 (Deterministic properties)**: Computes exact facts about the input object (e.g. `connected`, `vertex_triangle_cover`, `edge_triangle_cover`, `bridgeless`, exact `Fraction` values).
- **Layer 2 (Structured `target_claim` check)**:
  - `applicability: "applicable"`, `relation: "refutes"` — all declared `assumptions` hold AND `conclusion` fails (valid counterexample).
  - `applicability: "premise_not_satisfied"`, `relation: "inapplicable"` — at least one required assumption fails; the object CANNOT refute the target claim.
  - `applicability: "applicable"`, `relation: "illustrates"` — all assumptions and conclusion hold on this single instance (illustrates a universal claim, does not prove it).
  - `applicability: "unassessed"` — no `target_claim` was provided; interpret the mathematical relation explicitly in prose rather than claiming tool-endorsed refutation.

## 2. Ledger verification fields

When calling `verify-evidence`, inspect four distinct fields:
- `record_found`: whether `evidence_id` exists in the ledger.
- `execution_successful`: `true` iff `execution_status == "ok"`. Rejected or errored tool calls NEVER pass verification (`valid: false`, `usable_as_evidence: false`).
- `binding_status`: `"verified"` only when at least one binding field (`expected_draft_sha256`, `expected_input_digest`, `expected_domain_kind`, `expected_claim_id`) was provided and matched; `"unverified"` if no context was supplied; `"mismatch"` if stale or out-of-scope.
- `usable_as_evidence`: `true` only when found, successful, bound, and not `inapplicable`. Never cite an `evidence_id` with `execution_status != "ok"` or `relation == "inapplicable"` as supporting or refuting evidence.

## 3. Source provenance trust

- `host_raw`: independently confirmed ONLY when passed through a trusted host channel.
- `user_file`: independently confirmed ONLY when read directly from `file_path` by the runtime.
- `model_copy`: model-copied text; internally consistent only (`independently_confirmed: false`).
- `model_summary`: explanatory summary only (`may_represent_original_draft: false`).
- `unverified`: automatically assigned whenever a caller claims `host_raw` or `user_file` without a trusted runtime path.

## 4. Handling revisions and missing material

- Whenever the user edits the proof or graph, re-run `index-proof` / `check-graph` and treat previous `evidence_id`s as stale (`STALE_DRAFT`).
- In `trace-step`, a claim with `material_status: "missing"` produces `blocked_missing_material`, meaning the provided materials are insufficient to close the route — NOT that the missing lemma is mathematically false.
