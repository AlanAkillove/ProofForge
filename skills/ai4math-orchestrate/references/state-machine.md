# AI4Math State Machine

Use artifact evidence, not conversational confidence, to advance stages.

## Stages

| Stage | Required artifacts | Gate |
|---|---|---|
| `IDEA` | Informal topic | No gate |
| `SPECIFIED` | `problem-contract.yaml` | Objective, definitions, assumptions, conclusion, success criteria, and stop conditions are explicit |
| `FALSIFICATION_SCREENED` | `falsification-report.yaml` | Required attacks ran; verdict is not mislabeled as proof |
| `ROUTES_EXPLORED` | `route-portfolio.yaml` | Compare candidate routes |
| `ROUTES_SELECTED` | `route-decision.yaml` | Record the selected route and reasons |
| `BLUEPRINTED` | `proof-dag.yaml` | DAG has unique IDs, existing dependencies, no cycles, and reachable root |
| `INFORMALLY_CLOSED` | lemma certificates | Key leaves are checked or explicitly marked as risks |
| `FORMALIZED` | Lean project plus formalization map | Selected theorem statements build |
| `AUDITED` | fidelity audit plus Lean trust audit | Critical findings are absent or explicitly accepted by the user |
| `WRITTEN` | human proof or manuscript | Claims match evidence levels |
| `RELEASE_CANDIDATE` | release audit | Citations, novelty, code, Lean, and disclosures are complete |

## Review stops

A rejected contract or counterexample report can return `BLOCKED`. An unfinished screen or unresolved audit returns `REVIEW_REQUIRED`. Check statement fidelity before implementing Lean proofs. A complete inventory still requires independent release review. The current script cannot grant release approval.

## Routing Defaults

- Missing or mutable theorem: `$specify-math-problem`.
- Frozen theorem with no counterexample screen: `$falsify-math-claim`.
- Proof idea with no dependency graph: `$build-proof-dag`.
- Lean statement with unclear meaning: `$audit-formalization-fidelity`.
- Lean proof claimed as evidence: `$audit-lean-project`.

## Hard Stop Conditions

- Counterexample found.
- Target statement changed without a new contract.
- Proof DAG invalid.
- Lean release theorem depends on `sorryAx`.
- Lean statement is not faithful to the contract.
- Release claim outruns evidence.
