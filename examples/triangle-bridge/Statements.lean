-- Self-contained D1 Lean 4.32.0 fixture for Case D (no Mathlib dependency).
-- Proves that under the strengthened edge-triangle-cover premise (`hedge`),
-- deleting any edge of a connected simple graph preserves connectivity.
-- Note: This compiles with zero `sorry` and standard axioms only, illustrating
-- that compiler acceptance alone does NOT certify fidelity to the weaker
-- vertex-triangle-cover natural-language claim.

structure SimpleGraph (V : Type) where
  Adj : V → V → Prop
  symm : ∀ {x y : V}, Adj x y → Adj y x
  loopless : ∀ {x : V}, ¬ Adj x x

inductive Reachable {V : Type} (G : SimpleGraph V) : V → V → Prop
  | refl (x : V) : Reachable G x x
  | step {x y z : V} : G.Adj x y → Reachable G y z → Reachable G x z

def Connected {V : Type} (G : SimpleGraph V) : Prop :=
  ∀ a b : V, Reachable G a b

def deleteEdge {V : Type} (G : SimpleGraph V) (u v : V) : SimpleGraph V where
  Adj x y := G.Adj x y ∧ ¬((x = u ∧ y = v) ∨ (x = v ∧ y = u))
  symm := by
    intro x y h
    refine ⟨G.symm h.1, ?_⟩
    intro hbad
    apply h.2
    cases hbad with
    | inl h1 => exact Or.inr ⟨h1.2, h1.1⟩
    | inr h2 => exact Or.inl ⟨h2.2, h2.1⟩
  loopless := by
    intro x h
    exact G.loopless h.1

private theorem reachable_trans {V : Type} {G : SimpleGraph V} {a b c : V}
    (h1 : Reachable G a b) (h2 : Reachable G b c) : Reachable G a c := by
  induction h1 with
  | refl _ => exact h2
  | step hadj _ ih => exact Reachable.step hadj (ih h2)

theorem no_bridge_of_triangle_cover {V : Type} (G : SimpleGraph V)
    (hconn : Connected G)
    (hedge : ∀ u v : V, G.Adj u v → ∃ w : V, G.Adj u w ∧ G.Adj v w) :
    ∀ u v : V, G.Adj u v → Connected (deleteEdge G u v) := by
  intro u v huv a b
  have hab : Reachable G a b := hconn a b
  induction hab with
  | refl x => exact Reachable.refl x
  | @step x y z hxy _ ih =>
      by_cases hdel : (x = u ∧ y = v) ∨ (x = v ∧ y = u)
      · obtain ⟨w, huw, hvw⟩ := hedge u v huv
        have hwu_ne : w ≠ u := fun h => G.loopless (h ▸ huw)
        have hwv_ne : w ≠ v := fun h => G.loopless (h ▸ hvw)
        have huw_del : (deleteEdge G u v).Adj u w := by
          refine ⟨huw, ?_⟩
          intro hbad
          cases hbad with
          | inl h1 => exact hwv_ne h1.2
          | inr h2 => exact G.loopless (h2.1 ▸ huv)
        have hwv_del : (deleteEdge G u v).Adj w v := by
          refine ⟨G.symm hvw, ?_⟩
          intro hbad
          cases hbad with
          | inl h1 => exact hwu_ne h1.1
          | inr h2 => exact G.loopless (h2.2 ▸ huv)
        have hvw_del : (deleteEdge G u v).Adj v w := (deleteEdge G u v).symm hwv_del
        have hwu_del : (deleteEdge G u v).Adj w u := (deleteEdge G u v).symm huw_del
        cases hdel with
        | inl h1 =>
            rcases h1 with ⟨rfl, rfl⟩
            exact reachable_trans (Reachable.step huw_del (Reachable.step hwv_del (Reachable.refl _))) ih
        | inr h2 =>
            rcases h2 with ⟨rfl, rfl⟩
            exact reachable_trans (Reachable.step hvw_del (Reachable.step hwu_del (Reachable.refl _))) ih
      · exact Reachable.step ⟨hxy, hdel⟩ ih
