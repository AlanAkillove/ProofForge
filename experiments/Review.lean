-- Both declarations in each section compile. Compare the types, not their names.
namespace Review

theorem sample1 (F : Nat → Nat → Prop) (h : ∃ x, ∀ i, F i x) :
    ∀ i j, ∃ x, F i x ∧ F j x := by
  obtain ⟨x, hx⟩ := h
  exact fun i j => ⟨x, hx i, hx j⟩

theorem sample2 (F : Nat → Nat → Prop) (h : ∃ x, ∀ i, F i x) :
    ∀ i j, (∃ x, F i x) ∧ (∃ y, F j y) := by
  obtain ⟨x, hx⟩ := h
  exact fun i j => ⟨⟨x, hx i⟩, ⟨x, hx j⟩⟩

theorem sample3 (F : Nat → Nat → Prop) (h : ∀ i j, ∃ x, F i x ∧ F j x) :
    ∀ i, ∃ x, F i x := by
  intro i
  obtain ⟨x, hx, _⟩ := h i i
  exact ⟨x, hx⟩

theorem sample4 (F : Nat → Nat → Prop) (h : ∃ x, ∀ i, F i x) :
    ∀ i, ∃ x, F i x := by
  obtain ⟨x, hx⟩ := h
  exact fun i => ⟨x, hx i⟩

end Review

#print axioms Review.sample1
#print axioms Review.sample2
#print axioms Review.sample3
#print axioms Review.sample4
