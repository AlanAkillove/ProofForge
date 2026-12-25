# Contributing to ProofForge

Thank you for helping improve ProofForge. This project is about reliable AI-assisted mathematical workflows, so contributions should improve either mathematical clarity, auditability, reproducibility, or developer ergonomics.

## Ways to Contribute

- Edit active skills in `plugin/skills/`. Keep historical prompts in `experiments/fixtures/rc2/` unchanged.
- Tighten artifact schemas.
- Add realistic mathematical examples.
- Improve Lean/Lake fixtures.
- Improve validation scripts.
- Improve documentation.
- Report unclear workflow boundaries or unsafe defaults.

## Development Setup

Install Python dependencies:

```powershell
py -3.10 -m pip install -r requirements-dev.txt
```

Run the main checks:

```powershell
py -3.10 scripts\validate_skills.py plugin/skills
py -3.10 scripts\validate_skills.py skills
py -3.10 scripts\validate_artifacts.py examples
py -3.10 scripts\validate_plugin_manifest.py .codex-plugin\plugin.json
```

Build the Lean fixture:

```powershell
cd examples\even-square\lean
lake build
```

## Pull Request Checklist

Before opening a pull request:

- Run the relevant validators.
- Add or update tests/fixtures for changed scripts.
- Update README or `docs/mvp-usage.md` when behavior changes.
- Update `CHANGELOG.md`.
- Keep skill directories minimal: no extra README, changelog, or unrelated notes inside individual skill folders.
- Do not add generated build outputs such as `.lake/`, `__pycache__/`, or temporary research runs.

## Skill Contributions

New skills should follow the existing structure:

```text
skills/<skill-name>/
  SKILL.md
  agents/openai.yaml
  references/
  scripts/        optional
```

Keep `SKILL.md` concise. Put detailed checklists in `references/` and deterministic checks in `scripts/`.

## Artifact Contributions

If you introduce a new artifact type:

- add an example under `examples/`;
- add or update a schema under `schemas/`;
- update `scripts/validate_artifacts.py`;
- document the artifact in the relevant skill.

## Reporting Issues

When reporting a bug, include:

- operating system;
- Python version;
- Lean/Lake version if relevant;
- command run;
- expected result;
- actual result;
- minimal artifact or example that reproduces the issue.

## Review Philosophy

ProofForge values skeptical review. A useful review may reject a proof route, find a counterexample, or show that a Lean statement proves the wrong theorem. That is a success mode, not a failure.
