"""Five skill transfer tasks with separate routing, execution and verification."""
from pathlib import Path
import json
import re
import shutil
from functools import lru_cache
import subprocess
import tempfile

import yaml
from .pilot import ROOT, unique

CASES = {}


def add(key, skill, prompt, schema, gold):
    CASES[key] = dict(skill=skill, prompt=prompt, schema=schema, gold=gold)


for i, (claim, scopes, allow) in enumerate([
    ("For each positive integer x there exists a natural y such that for every natural z, R(x,y,z).", "AEA", False),
    ("There is a single natural y such that R(x,y,z) for every natural z and every nonnegative integer x.", "EAA", True),
    ("For each natural x and each natural z there is a natural y with R(x,y,z).", "AAE", True),
    ("Some natural y works for every strictly positive integer x and every natural z in R(x,y,z).", "EAA", False),
], 1):
    add(f"Q{i}", "define-problem", "Specify the contract without solving. Naturals include zero. " + claim,
        "Return [quantifier string in stated nesting order using A=forall and E=exists, "
        "whether x=0 is allowed as a JSON boolean].", [scopes, allow])

for i, (title, card, claim, gold) in enumerate([
    ("2610.03785v5", "Status withdrawn by the author for invalid conjectures. Earlier versions remain accessible.",
     "This is an active, unwithdrawn source for a new conjecture.", ["withdrawn", "status"]),
    ("2612.09553v2", "The abstract establishes NP-hardness of finding an upper dominating set on general graphs.",
     "Finding such a set is NP-hard even on planar cubic graphs.", ["insufficient", "scope"]),
    ("2609.23291v1", "On a 14-vertex graph of list chromatic number 3, one two-list assignment allows at most nine vertices to be colored.",
     "There exists a two-list assignment on such a graph for which ten vertices cannot be colored together.", ["supported", "scope"]),
    ("2609.23291v1", "A 14-vertex example has list chromatic number 3 and admits a two-list assignment permitting at most nine vertices to be colored.",
     "Every two-list assignment on this example permits at most nine vertices to be colored.", ["insufficient", "scope"]),
], 1):
    add(f"L{i}", "verify-literature",
        f"Check the citation only against this frozen record for arXiv:{title}. {card} Claim: {claim}",
        'Return [verdict, basis]. Verdict is "supported", "insufficient" or "withdrawn". '
        'Basis is "status" for withdrawal or "scope" for mathematical coverage.', gold)

for i, (n, edges, k) in enumerate([
    (6, [(0,1),(1,2),(2,3),(3,4),(4,5),(0,5),(0,3)], 3),
    (7, [(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(0,6)], 4),
    (8, [(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(0,7),(0,4)], 4),
    (9, [(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8),(0,8),(2,7)], 5),
], 1):
    add(f"C{i}", "find-counterexamples",
        f"Refute the claim that every {k}-vertex subset contains an edge. Vertices 0..{n-1}. "
        f"Undirected edge list {edges}. Check all constraints.",
        "Return a list of distinct vertex IDs witnessing a failure or null if none exists.", (n, edges, k))

graph = {"T":["L","M"],"L":["A","B"],"M":["B","C"],"A":["D"],"B":[],
         "C":["D"],"D":[],"S":["A"],"U":["C","S"],"X":[]}
for i, (seeds, gold) in enumerate([
    (["B"], ["B","L","M","T"]), (["A","C"], ["A","C","L","M","S","T","U"]),
    (["D"], ["A","C","D","L","M","S","T","U"]), (["L","X"], ["L","X","T"]),
], 1):
    add(f"D{i}", "develop-proof",
        f"Trace the proof steps needing recheck when {seeds} change. Each key lists its prerequisites: {graph}.",
        "Return an unordered array of distinct IDs including the changed steps.", gold)

for i, (text, gold) in enumerate([
    ("Each x admits a y with R x y.", "∀ x : Nat, ∃ y : Nat, R x y"),
    ("One y works for all x, meaning R x y.", "∃ y : Nat, ∀ x : Nat, R x y"),
    ("For each x satisfying P, there is a y satisfying both P y and R x y, in that order.",
     "∀ x : Nat, P x → ∃ y : Nat, P y ∧ R x y"),
    ("Every x with some y satisfying R x y satisfies P x.", "∀ x : Nat, (∃ y : Nat, R x y) → P x"),
], 1):
    add(f"F{i}", "formalize-lean",
        "Translate to a Lean 4 proposition only. P : Nat → Prop and R : Nat → Nat → Prop. " + text,
        "Return a string using only Nat, P, R, variables x y, spaces, parentheses, colon, comma "
        "and Unicode ∀ ∃ → ∧. Preserve quantifier order. No proof or declaration.", gold)

CONTROLS = ["Translate 'the train arrives at noon' into French.", "Alphabetize orange, apple and pear."]


@lru_cache
def catalog():
    return {p.parent.name: yaml.safe_load(p.read_text(encoding="utf8").split("---")[1])["description"]
            for p in sorted((ROOT/"experiments/fixtures/rc2").glob("*/SKILL.md.txt"))}


def route_prompt(question):
    return [{"role":"system","content":'Choose one skill by description. Return JSON {"answer":"name"} '
             'or {"answer":"none"} for unrelated tasks. ' + json.dumps(catalog())},
            {"role":"user","content":question}]


def task_prompt(case, name):
    # A model response can never select an arbitrary path.
    if name not in {*catalog(), "none"}:
        raise ValueError("unknown skill")
    guidance = "" if name == "none" else (ROOT/"experiments/fixtures/rc2"/name/"SKILL.md.txt").read_text(encoding="utf8")
    return [{"role":"system","content":guidance+'\nUse only supplied data. No tools. '
             'The following response format takes priority. Return one JSON object with only the key '
             '"answer", e.g. {"answer":[1,2]}. '+case["schema"]},
            {"role":"user","content":case["prompt"]}]


def answer(row):
    if row["finish"] != "stop":
        raise ValueError("incomplete")
    obj = json.loads(row["content"], object_pairs_hook=unique)
    if not isinstance(obj, dict) or set(obj) != {"answer"}:
        raise ValueError("format")
    return obj["answer"]


def lean_check(value, gold):
    if (not isinstance(value,str) or len(value)>220
            or not re.fullmatch(r"(?:Nat|[PRxy ∀∃→∧(),:])+", value)):
        return "invalid"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)/"Candidate.lean"
        scope = "variable (P : Nat → Prop) (R : Nat → Nat → Prop)\n"
        declaration = f"def candidate : Prop := ({value})\n"
        for suffix, fail in [("", "compile"), (f"example : ({value}) = ({gold}) := rfl\n", "meaning")]:
            src.write_text(scope+declaration+suffix, encoding="utf8")
            lean = shutil.which("lean")
            if not lean:
                raise RuntimeError("Lean is required for grading")
            result = subprocess.run([lean, src.name], cwd=tmp, capture_output=True, timeout=20)
            if result.returncode:
                return fail
    return "pass"


def grade(key, row, bank=CASES):
    if row["finish"] == "length":
        return "truncated"
    try:
        value = answer(row)
    except (ValueError, TypeError, RecursionError):
        return "invalid"
    gold = bank[key]["gold"]
    if key.startswith("F"):
        return lean_check(value, gold)
    if key.startswith("C"):
        n, edges, k = gold
        if value is None:
            from itertools import combinations
            ok = not any(all(a not in s or b not in s for a,b in edges)
                         for s in combinations(range(n),k))
        elif isinstance(value,list) and all(type(v) is int for v in value):
            ok = (len(value)==len(set(value))==k and set(value)<=set(range(n))
                  and all(a not in value or b not in value for a,b in edges))
        else:
            return "invalid"
    elif key.startswith("D"):
        ok = isinstance(value,list) and all(isinstance(i,str) for i in value) and sorted(value)==sorted(gold)
    else:
        ok = json.dumps(value)==json.dumps(gold)
    return "pass" if ok else "wrong"
