# Formalization Fidelity Checklist

The question is whether the Lean statement means the same thing as the frozen informal statement.

## Clause Mapping

- Map every informal object, variable, assumption, and conclusion to Lean.
- Map every Lean hypothesis back to the informal contract or approved dependencies.
- Record missing clauses and extra clauses separately.

## Drift Checks

- Conclusion weakened.
- Assumptions strengthened.
- Quantifier order changed.
- Type or domain narrowed.
- Empty or impossible premise creates vacuity.
- Nonempty, finite, connected, simple, positive, regular, or nondegenerate condition lost.
- Constructive claim replaced by unexplained existence.
- Quotient, equivalence relation, coercion, or subtype changed the theorem.
- A definition encodes the answer directly.

## Probes

Use small positive examples, negative examples, boundary cases, and counterfactual variants. A probe can be informal, computational, or Lean-based, but its purpose is semantic alignment, not proving the theorem.

## Verdicts

- `pass`: every material clause is mapped and no critical drift exists.
- `conditional`: minor gaps remain, but the core theorem appears faithful.
- `fail`: a critical or major mismatch changes the theorem being proved.
