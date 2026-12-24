---
name: map-math-literature
description: Use when asked to check prior results, citations and whether sources support a novelty claim.
---

# Map Math Literature

## Overview

Use this skill to separate verified literature facts from author claims, secondary summaries, and agent inference. The output is a literature ledger, not a proof.

## Procedure

1. Start from the frozen `problem-contract.yaml`.
2. Search primary sources first: papers, books, official project pages, theorem library docs, and author-maintained pages.
3. Record exact source metadata, access date, version, and which claim each source supports.
4. Identify definition variants and notation conflicts.
5. Record known positive results, negative results, examples, counterexamples, and boundary cases.
6. Mark novelty status as `unknown`, `possibly-new`, `known`, `conflicting`, or `needs-expert-review`.
7. Save a claim-source matrix.

## Evidence Rules

- Do not treat "no source found" as novelty.
- Do not cite a secondary article for a technical theorem when a primary source is available.
- Clearly label agent inference.
- Re-check dates and versions for recent or unstable results.
- Preserve URLs, arXiv identifiers, theorem names, page or section numbers when available.

## Output

Create or update `literature-ledger.yaml` using `references/literature-ledger-template.yaml`. If the user asks for prose, also write a short `literature-map.md`.

## Review guidance

Before claiming a question is open, check the latest source version, corrections and subsequent work. Record the search date, source version and exact theorem or page. If current sources are unavailable, mark the status unresolved.
