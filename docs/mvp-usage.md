# MVP Usage

This repository currently ships fourteen AI4Math workflow skills:

- `ai4math-orchestrate`
- `specify-math-problem`
- `map-math-literature`
- `falsify-math-claim`
- `explore-proof-routes`
- `select-proof-strategy`
- `build-proof-dag`
- `prove-proof-node`
- `formalize-math-statement`
- `formalize-proof-dag`
- `audit-formalization-fidelity`
- `audit-lean-project`
- `write-math-manuscript`
- `audit-math-release`

## Setup

Follow the [installation guide](../README.md#installation) and run all
commands from the checkout root. The bad Lean sample intentionally triggers
a nonzero scanner result.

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
