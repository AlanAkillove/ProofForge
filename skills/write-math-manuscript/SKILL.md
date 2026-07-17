---
name: write-math-manuscript
description: Convert audited AI4Math artifacts into a readable mathematical manuscript, proof note, or preprint draft. Use after proof nodes, computations, Lean artifacts, and audits exist, when Codex should explain the theorem, organize definitions and proofs, state evidence levels, disclose AI assistance, and separate human-readable mathematics from machine certificates.
---

# Write Math Manuscript

## Overview

Use this skill to turn artifacts into mathematics a human can read. The manuscript should explain why the proof works, not merely replay the search trace.

## Procedure

1. Read the problem contract, literature ledger, route decision, Proof DAG, lemma certificates, computations, formalization map, and audit reports.
2. State the theorem exactly as approved in the problem contract.
3. Introduce definitions and notation in the order needed by the human proof.
4. Compress technical DAG nodes into conceptual lemmas when this preserves correctness.
5. Separate proof, computational certificate, Lean certificate, and heuristic search notes.
6. Add an evidence table for main claims.
7. Add AI contribution and verification disclosure.
8. Mark every unresolved gap, conditional result, or non-release sketch.

## Writing Rules

- Do not publish machine output as prose without mathematical reorganization.
- Do not claim novelty beyond the literature ledger.
- Do not claim Lean verification unless the Lean trust audit supports it.
- Do not claim semantic correctness of formalization unless the fidelity audit supports it.
- Move failed routes and search residue to notes or appendices unless they clarify the proof.

## Output

Use `references/manuscript-outline.md` for structure and `references/ai-disclosure-template.md` for disclosure language. Write the manuscript as `manuscript.md`, `human_proof.tex`, or the format requested by the user.
