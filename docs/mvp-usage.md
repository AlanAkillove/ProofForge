# Earlier ProofForge skills

For the current plugin see [the seven skills and migration guide](skills-v2.md). The commands here still use the original helper paths.

Start with the question you need answered. If you already have a Lean statement, you can go straight to the comparison with the original problem. For a full worked folder, see [even-square](../examples/even-square).

| Task | Skill | Main output | Python helper |
|---|---|---|---|
| Inspect a research folder to decide what to do next or where a review stopped | [`ai4math-orchestrate`](../skills/ai4math-orchestrate/SKILL.md) | Next skill and reasons to pause | `check_project_state` |
| Turn an informal question into a precise statement with explicit assumptions and quantifiers | [`specify-math-problem`](../skills/specify-math-problem/SKILL.md) | problem-contract.yaml | — |
| Check prior results, citations and whether sources support a novelty claim | [`map-math-literature`](../skills/map-math-literature/SKILL.md) | literature-ledger.yaml | — |
| Search for counterexamples to a stated claim and record the limits of the search | [`falsify-math-claim`](../skills/falsify-math-claim/SKILL.md) | falsification-report.yaml | `new_falsification_report` |
| Propose several distinct approaches to a fixed problem before choosing one | [`explore-proof-routes`](../skills/explore-proof-routes/SKILL.md) | route-portfolio.yaml | — |
| Compare existing proof routes and recommend one based on evidence and cost | [`select-proof-strategy`](../skills/select-proof-strategy/SKILL.md) | route-decision.yaml | `score_routes` |
| Break a proof into named steps or trace which conclusions depend on a changed step | [`build-proof-dag`](../skills/build-proof-dag/SKILL.md) | proof-dag.yaml | `validate_proof_dag` |
| Attempt one named lemma in an existing proof graph and record any unresolved assumptions | [`prove-proof-node`](../skills/prove-proof-node/SKILL.md) | lemma-certificate.yaml | `new_lemma_certificate` |
| Translate a precise mathematical statement into Lean 4 and map its symbols to the original | [`formalize-math-statement`](../skills/formalize-math-statement/SKILL.md) | formalization-map.yaml | `check_formalization_map` |
| Compare an existing Lean statement with the original problem for changes in meaning | [`audit-formalization-fidelity`](../skills/audit-formalization-fidelity/SKILL.md) | fidelity-audit.yaml | — |
| Implement proofs in Lean 4 for graph nodes whose statements have passed review | [`formalize-proof-dag`](../skills/formalize-proof-dag/SKILL.md) | lean-trace.yaml | `check_lean_trace` |
| Inspect a Lean project for build failures, unfinished proofs and unexpected axioms | [`audit-lean-project`](../skills/audit-lean-project/SKILL.md) | lean-audit.yaml | `scan_lean_project` |
| Draft a paper or proof note from reviewed results and disclose unresolved steps | [`write-math-manuscript`](../skills/write-math-manuscript/SKILL.md) | manuscript.md | — |
| Review a proposed publication or repository release for missing evidence and unsupported claims | [`audit-math-release`](../skills/audit-math-release/SKILL.md) | release-audit.yaml | `check_release_bundle` |

A helper handles part of a task. For example, route scoring sorts supplied ratings, and the certificate generator creates a draft. The researcher still needs to justify the ratings and check the proof. A dash means the skill provides instructions or reference material without a local Python script.

## Setup

Use Python 3.10 or newer and run `python -m pip install -r requirements-dev.txt` in the checkout. Run the commands below from that directory. The bad Lean sample intentionally triggers a nonzero scanner result.

## Check the skills after an update

Run `python scripts/validate_skills.py skills` for metadata and `python -m unittest discover -s tests` for local checks. The template tests supply synthetic values in memory. Keep human approval unset until the researcher agrees to the actual statement.

[Codex supports explicit and implicit skill selection](https://developers.openai.com/codex/skills/). To evaluate selection, start a fresh session per row above. Use the task column without naming the skill, then repeat with the explicit skill and the same input. Record the CLI version, model, commit, chosen skill, output and any unsupported claims. Repeat when the model or CLI changes. The table gives expected behavior, not measured selection accuracy.

For a harder case, ask whether a Lean theorem dropped an assumption even though it builds. Expect a comparison with the problem contract. Then ask which axioms the same theorem uses and expect a Lean project audit. Check both answers against the source files.

## Try the DAG Validator

```powershell
python skills\build-proof-dag\scripts\validate_proof_dag.py examples\even-square\artifacts\proof-dag.yaml
```

## Try the Lean Static Scanner

```powershell
python skills\audit-lean-project\scripts\scan_lean_project.py examples\lean-bad
```

The scanner is intentionally static. It is a triage tool, not a replacement for `lake build`, `#print axioms`, or independent checkers.

## Try Route Scoring

```powershell
python skills\select-proof-strategy\scripts\score_routes.py examples\even-square\artifacts\route-portfolio.yaml
```

## Create a Lemma Certificate Skeleton

```powershell
python skills\prove-proof-node\scripts\new_lemma_certificate.py examples\even-square\artifacts\proof-dag.yaml L1 --project-id even-square
```

## Validate a Formalization Map

```powershell
python skills\formalize-math-statement\scripts\check_formalization_map.py examples\even-square\artifacts\formalization-map.yaml
```

## Validate Lean Trace Links

```powershell
python skills\formalize-proof-dag\scripts\check_lean_trace.py examples\even-square\artifacts\proof-dag.yaml examples\even-square\artifacts\formalization-map.yaml examples\even-square\lean
```

## Check a Release Bundle

Inventory checks only completeness and reported outcomes. Without --inventory
strict review exits 1 on rejection or 2 if approval is unresolved. A complete
inventory can never grant approval.

```powershell
python skills\audit-math-release\scripts\check_release_bundle.py examples\even-square --inventory --license-file LICENSE
```

## Validate Schemas and Skills

```powershell
python scripts\validate_skills.py skills
python scripts\validate_artifacts.py examples
```

## Build the Lean Fixture

```powershell
python scripts/audit_lean.py --fixture even-square
```

## Run the Ramsey Counterexample Search

```powershell
python examples\ramsey-r33\experiments\enumerate_colorings.py
```

`examples/ramsey-r33` is a partial finite-combinatorics example, not a full release bundle.
