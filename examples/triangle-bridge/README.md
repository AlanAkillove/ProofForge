# Self-Contained Lean 4 Formalization of the Strengthened Edge-Cover Theorem

`Statements.lean` provides a **self-contained Lean 4 formalization** of the strengthened edge-cover theorem (`no_bridge_of_triangle_cover`): in a connected simple graph where every edge belongs to a triangle, deleting any single edge leaves the graph connected.

## Definition Differences vs. Mathlib (`Mathlib.Combinatorics.SimpleGraph`)

To keep this fixture zero-dependency and fast to audit in CI without pulling all of Mathlib, `Statements.lean` defines its own lightweight `SimpleGraph`, `Reachable`, `Connected`, and `deleteEdge`:

1. **`Connected` on empty vertex types**: Here `Connected G` is defined as `∀ a b : V, Reachable G a b`, which holds vacuously when `V` is empty. By contrast, Mathlib's `SimpleGraph.Connected` additionally requires `Nonempty V`. On the intended theorem domain ($n \ge 4$, or any graph with an edge `G.Adj u v`), `V` is automatically nonempty so the target theorem is unaffected.
2. **Graph representation**: `SimpleGraph V` uses a symmetric, loopless adjacency relation `Adj : V → V → Prop` directly rather than Mathlib's full `Sym2`-based API.

Readers comparing this file against a Mathlib-based signature should note these explicit definition boundaries as part of ProofForge's **formalization fidelity** check.
