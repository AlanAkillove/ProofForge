# AI proof reading and four-object separation

Default to **Review** mode when a reader pastes an AI-generated proof or Lean statement. Expand into **Explain** (terminology unpacking, motivation) or **Explore** (condition perturbation, counterexamples, transfer checks) only when requested or clearly helpful.

## Keep four objects separate

Always report separately:
1. **Original claim**: whether the mathematical statement is proved, refuted by a valid counterexample, checked on a finite domain, or open.
2. **Proof derivation**: earliest unsupported step, which lemmas remain independently valid, and which routes are blocked.
3. **Formalization statement**: separate *trust* (signature only = unverified build/axioms) from *fidelity* (domain, finiteness, quantifier order, strengthened premises, vacuous boundary cases).
4. **Computational evidence**: bind each check to the exact draft, input object, domain, and relation (`supports`, `refutes`, `illustrates`, `separates_conditions`). Never reuse a local counterexample as a global counterexample, and invalidate old evidence whenever the draft or graph changes.

## Terminology unpacking without dropping conditions

Classify technical terms as necessary, standard, equivalent packaging (state the implied construction, e.g. clique complex), or undefined/ambiguous. When restating a high-risk step in plain language, explicitly preserve every hypothesis (such as connectivity, simplicity, finiteness, and quantifier target) and label added material as `original`, `expanded step`, `faithful restatement`, `added assumption`, or `alternative proof`.

## Condition perturbation

When testing a modified assumption, answer four items: what changed, the first derivation step that stops applying, whether the conclusion still holds, and what current evidence actually establishes. Never treat method dependence as mathematical necessity without an independent counterexample or proof.

## Deterministic local tools

When local execution is available, verify anchors, finite graphs, exact arithmetic/divisibility, and bipartite claim/route dependencies with `python scripts/proof_reading.py` (subcommands `index-proof`, `check-graph`, `eval-exact`, `trace-step`, `verify-evidence`) or the equivalent QwenPaw plugin tools (`proofforge_*`). If tools are unavailable or out of scope, state that explicitly and fall back to labeled manual reasoning without fabricating evidence IDs.

See the companion references before constructing tool calls or interpreting tool outputs:
- `references/tool-usage.md` — when to call each tool, how to choose operations, and how to pass `target_claim` and session `--ledger`.
- `references/evidence-semantics.md` — two-layer applicability (`applicable` vs `premise_not_satisfied` vs `unassessed`), source provenance (`host_raw`/`user_file` vs `model_copy`/`unverified`), and handling draft revisions or missing material.
- `references/example-requests.md` — minimal copy-pasteable JSON payloads for each primitive.
