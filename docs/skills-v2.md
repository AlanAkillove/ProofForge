# Choosing a ProofForge skill

Start with the part of the problem you want help with. A translation can end with a Lean statement. A request to trace a changed premise can end with a list of affected conclusions.

| What you want to do | Current skill | Previous entry points |
|---|---|---|
| Pin down domains, quantifiers and boundary cases | [define-problem](../plugin/skills/define-problem/SKILL.md) | specify-math-problem |
| Verify a source, version or novelty claim | [verify-literature](../plugin/skills/verify-literature/SKILL.md) | map-math-literature |
| Find or check a witness against a claim | [find-counterexamples](../plugin/skills/find-counterexamples/SKILL.md) | falsify-math-claim |
| Explore or compare approaches, check dependencies or prove a lemma | [develop-proof](../plugin/skills/develop-proof/SKILL.md) | explore-proof-routes, select-proof-strategy, build-proof-dag, prove-proof-node |
| Translate a statement or implement a reviewed proof | [formalize-lean](../plugin/skills/formalize-lean/SKILL.md) | formalize-math-statement, formalize-proof-dag |
| Check statement fidelity or inspect Lean declarations and axioms | [audit-formalization](../plugin/skills/audit-formalization/SKILL.md) | audit-formalization-fidelity, audit-lean-project |
| Review an informal argument, prepare a draft or check a release | [review-research](../plugin/skills/review-research/SKILL.md) | write-math-manuscript, audit-math-release |

For the remaining entry point, ai4math-orchestrate, run the status command from the repository root after installing the [Python dependencies](../requirements-dev.txt).

~~~sh
python scripts/project_status.py examples/even-square
~~~

The result suggests `review-research` with task `release`. A missing license in a project folder and an unresolved independent review can still block publication. Inspect the reported blockers and original files before advancing. The file inventory cannot verify every lemma.

## Using existing projects

For 0.2.0-rc.3, replace any direct path to `skills-v2/` with `plugin/skills/`. The seven invocation names are unchanged. Update older saved prompts using the table above. The plugin manifest selects [plugin/skills/](../plugin/skills/). The [original folders](../skills/) retain the templates, helper scripts and previous instructions for older commands and comparisons. Keep the whole plugin together so relative links continue to work. The old status command still emits legacy names. Existing research records need no conversion.

## Examples

- “Use $proof-forge:develop-proof to compare these two attempts. Stop before writing a proof.” Expect a comparison that identifies an obstacle for each route.
- “Use $proof-forge:formalize-lean to translate only the statement.” Expect a declaration and the correspondence between its variables and the original statement.
- “Use $proof-forge:audit-formalization to check whether this theorem still uses a shared witness.” Expect a clause comparison. For an independent review, start a new session with the source statement and declaration.
- “Use $proof-forge:review-research to check the proof even if the final conclusion is true.” Expect the first unsupported inference or an explanation of why each contested step follows.

See the [comparison protocol](../experiments/SKILLS_V2.md) for what the automated experiment covers.
