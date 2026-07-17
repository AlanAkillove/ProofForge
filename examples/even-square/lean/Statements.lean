import Std.Tactic

-- AI4Math fixture file.
-- node_id: T0

def IsEven (n : Int) : Prop := Exists (fun k : Int => n = 2 * k)

theorem even_square (n : Int) : IsEven n -> IsEven (n * n) := by
  intro hn
  cases hn with
  | intro k hk =>
      exact Exists.intro (k * (2 * k)) (by
        rw [hk]
        rw [Int.mul_assoc])
