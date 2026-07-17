# Statement Formalization Checklist

Use this checklist before proof implementation.

## Coverage

- Every informal variable has a Lean binder and type.
- Every informal assumption appears in Lean or is intentionally encoded in a type.
- Every informal conclusion has a Lean counterpart.
- Every domain restriction is explicit.
- Nonempty, finite, connected, simple, positive, regular, and nondegenerate conditions are not lost.
- Definitions do not make the theorem vacuous.

## Probes

Create probes when feasible:

- Positive examples that should satisfy the Lean statement.
- Negative examples that should fail.
- Boundary examples such as zero, empty, singleton, equality, singular, or disconnected cases.
- Counterfactual variants showing that a removed assumption changes meaning.

## Output Discipline

Do not merge statement formalization with proof search unless the theorem is tiny. Keep a formalization map even when the Lean statement looks obvious.
