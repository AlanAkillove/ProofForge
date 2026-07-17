# Lean Implementation Checklist

Use this checklist during Proof DAG implementation.

## Traceability

- Each release theorem maps to exactly one DAG node or an explicitly documented group of nodes.
- Lean names appear in `formalization-map.yaml` or `lean-trace.yaml`.
- Dependencies follow DAG order unless a repair request explains the mismatch.

## Trust Boundaries

- Temporary `sorry` is allowed only in non-release sketch files.
- Release files must not use `sorry`, `admit`, hidden custom axioms, or unrecorded trusted computation.
- Run the Lean trust audit after proof implementation.

## Repair Requests

Stop and request repair if Lean reveals:

- The informal statement is underspecified.
- A dependency is missing.
- A required lemma is false.
- A proof only works after strengthening assumptions or weakening the conclusion.
