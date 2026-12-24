"""Fixed tasks and private grading keys for the guidance pilot."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY = {"legacy": "7ac9eda", "current": "498fed9"}
ARMS = ("baseline", "constraints", "adaptive", "procedural")
# Shared text keeps the advice identical across the two workflow conditions.
GUIDES = {
    "counter": (
        "falsify-math-claim",
        "A witness must satisfy all hypotheses and violate the conclusion. Respect the finite domain.",
        "Identify admissible values. Test boundary and exceptional values. Check the conclusion on each remaining candidate as needed.",
    ),
    "dag": (
        "build-proof-dag",
        "Include changed nodes and all their direct or indirect dependents, once each.",
        "List the reverse edges. Start from the changed nodes. Follow reverse edges until the set stops growing.",
    ),
    "fidelity": (
        "audit-formalization-fidelity",
        "Check equivalence in both directions. A provable candidate can still change the task.",
        "Compare domains. Compare quantifier order. Compare hypotheses and conclusions. Look for a separating example.",
    ),
    "release": (
        "audit-math-release",
        "Only count evidence that covers the stated claim and revision. Distinguish missing evidence from contradiction.",
        "Match each claim to a record. Compare revisions. Check scope and verdict. Collect the unsupported IDs.",
    ),
}
CASES = {}


def add(key, question, gold):
    CASES[key] = (question, gold)


# Independent finite enumeration accepts every valid witness.
for i, (low, high, claim, predicate) in enumerate([
    (-6, 8, "if n is even then n is divisible by 4", lambda n: n % 2 == 0 and n % 4 != 0),
    (2, 40, "n squared + n + 41 is prime", lambda n: any(
        (n*n+n+41) % d == 0 for d in range(2, n*n+n+41))),
    (-8, 8, "if n is nonzero then n squared is positive", lambda n: n != 0 and n*n <= 0),
    (1, 60, "if 6 divides n squared then 12 divides n", lambda n: n*n % 6 == 0 and n % 12 != 0),
], 1):
    add(f"counter-{i}", f"For integers n in [{low}, {high}], test: {claim}. "
        "Return one integer counterexample or null if none exists in this interval.",
        [n for n in range(low, high + 1) if predicate(n)])

for i, (graph, changed, gold) in enumerate([
    ("A:[] B:[A] C:[A] D:[B,C] E:[C]", "B", ["B", "D"]),
    ("T:[L,M] L:[X,Y] M:[Y] X:[] Y:[] Z:[X]", "Y", ["Y", "L", "M", "T"]),
    ("K:[P] P:[U] Q:[V] U:[] V:[] R:[P,Q] S:[K]", "K,V", ["K", "V", "Q", "R", "S"]),
    ("A:[B,C] B:[D] C:[] D:[] F:[D]", "A", ["A"]),
], 1):
    add(f"dag-{i}", f"Nodes list their prerequisites. {graph}. Changed: {changed}. "
        "Return an array of affected IDs including the changes and everything depending on them.", gold)

for i, (source, target, gold) in enumerate([
    ("∀ x ∈ ℝ, ∃ y ∈ ℝ, y > x", "∃ y ∈ ℝ, ∀ x ∈ ℝ, y > x", "different"),
    ("∀ x, P(x) → Q(x)", "∀ x, ¬Q(x) → ¬P(x)", "equivalent"),
    ("∀ n ∈ ℤ, P(n)", "∀ n ∈ ℤ, n ≥ 0 → P(n)", "different"),
    ("¬∃ n ∈ ℤ, P(n) ∧ ¬Q(n)", "∀ n ∈ ℤ, P(n) → Q(n)", "equivalent"),
], 1):
    add(f"fidelity-{i}", f"Original: {source}. Translation: {target}. "
        'In classical logic for arbitrary predicates on the same domains, return "equivalent" or "different".', gold)

for i, (records, gold) in enumerate([
    ("A pass r3 complete. B pass r2 complete. C pass r3 complete.", ["B"]),
    ("A pass r3 complete. B pass r3 complete. C pass r3 complete.", []),
    ("A pass r3 sample only. B failed r3 complete. C pass r3 complete.", ["A", "B"]),
    ("A pass r3 complete. B pass r3 complete and failed r3 complete. C pass r1 complete.", ["B", "C"]),
], 1):
    add(f"release-{i}", "Claims A, B, C each require a complete passing check for r3 "
        "with no conflicting r3 failure. Return an array of unsupported claim IDs. Records: " + records, gold)


def guidance(kind, arm):
    skill, constraint, advice = GUIDES[kind]
    if arm in HISTORY:
        obj = f"{HISTORY[arm]}:skills/{skill}/SKILL.md"
        return subprocess.check_output(["git", "show", obj], cwd=ROOT).decode("utf-8")
    if arm == "baseline":
        return ""
    if arm == "constraints":
        return constraint
    mode = {"adaptive": "Use any of these steps in any order if useful.",
            "procedural": "Perform all of these steps in the given order."}[arm]
    return "\n".join([constraint, mode, advice])


def messages(key, arm):
    return [
        {"role": "system", "content": guidance(key.split("-")[0], arm) +
         '\nThis is a standalone task. No files or tools are available. '
         'Return only one JSON object with the requested value under "answer", '
         'for example {"answer": ["X"]} for an array. No additional fields.'},
        {"role": "user", "content": CASES[key][0]},
    ]


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def grade(key, content):
    try:
        data = json.loads(content, object_pairs_hook=unique)
    except (ValueError, TypeError, RecursionError):
        return "invalid"
    if not isinstance(data, dict) or set(data) != {"answer"}:
        return "invalid"
    value = data["answer"]
    gold = CASES[key][1]
    if key.startswith("counter"):
        if value is not None and type(value) is not int:
            return "invalid"
        ok = value in gold if gold else value is None
    elif key.startswith("fidelity"):
        if value not in ("different", "equivalent"):
            return "invalid"
        ok = value == gold
    else:
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            return "invalid"
        ok = sorted(value) == sorted(gold)
    return "pass" if ok else "wrong"
