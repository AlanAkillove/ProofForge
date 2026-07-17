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

## Install with Codex

Ask Codex:

```text
Install the Codex plugin from https://github.com/AlanAkillove/ProofForge
```

Then start a new Codex task so the plugin skills are loaded.

## Validate Skills

On Windows, prefer the launcher Python if `python` points to MSYS:

```powershell
py -3.10 -m pip install -r requirements-dev.txt
$validator = 'C:\Users\25771\.codex\skills\.system\skill-creator\scripts\quick_validate.py'
Get-ChildItem skills -Directory | ForEach-Object { py -3.10 $validator $_.FullName }
```

## Try the DAG Validator

```powershell
py -3.10 skills\build-proof-dag\scripts\validate_proof_dag.py examples\even-square\artifacts\proof-dag.yaml
```

## Try the Lean Static Scanner

```powershell
py -3.10 skills\audit-lean-project\scripts\scan_lean_project.py examples\lean-bad
```

The scanner is intentionally static. It is a triage tool, not a replacement for `lake build`, `#print axioms`, or independent checkers.

## Try Route Scoring

```powershell
py -3.10 skills\select-proof-strategy\scripts\score_routes.py examples\even-square\artifacts\route-portfolio.yaml
```

## Create a Lemma Certificate Skeleton

```powershell
py -3.10 skills\prove-proof-node\scripts\new_lemma_certificate.py examples\even-square\artifacts\proof-dag.yaml L1 --project-id even-square
```

## Validate a Formalization Map

```powershell
py -3.10 skills\formalize-math-statement\scripts\check_formalization_map.py examples\even-square\artifacts\formalization-map.yaml
```

## Validate Lean Trace Links

```powershell
py -3.10 skills\formalize-proof-dag\scripts\check_lean_trace.py examples\even-square\artifacts\proof-dag.yaml examples\even-square\artifacts\formalization-map.yaml examples\even-square\lean
```

## Check a Release Bundle

```powershell
py -3.10 skills\audit-math-release\scripts\check_release_bundle.py examples\even-square
```

## Validate Schemas and Skills

```powershell
py -3.10 scripts\validate_skills.py skills
py -3.10 scripts\validate_artifacts.py examples
```

## Build the Lean Fixture

```powershell
cd examples\even-square\lean
lake build
```

## Run the Ramsey Counterexample Search

```powershell
py -3.10 examples\ramsey-r33\experiments\enumerate_colorings.py
```

`examples/ramsey-r33` is a partial finite-combinatorics example, not a full release bundle.
