"""Paired proof audits. Only the dossier and question are sent to the model."""
import json
from pathlib import Path

from .pilot import unique

LEAN = Path(__file__).with_name("Review.lean")
BANK = {}


def pair(name, context, steps, variants, question, check):
    """Substitute exactly one fragment. Each variant carries its private first error."""
    for index, (fragment, first, reason) in enumerate(variants):
        suffix = "ab"[index]
        numbered = "\n".join(f"{i}. {step.replace('@', fragment)}"
                             for i, step in enumerate(steps, 1))
        BANK[f"{name}-{suffix}"] = {
            "pair": name, "family": name.split("-")[0],
            "question": f"{context}\n{numbered}\nIndependent check: {question}",
            "gold": {"first": first, "reason": reason, "check": check[index] if isinstance(check, tuple) else check},
        }


pair("lists-cover",
     "Two terminals choose colors from {1,2,3} and {4,5,6} respectively. "
     "Each monitor blocks a pair iff both colors occur in its list. "
     "The monitors have lists 124, 125, 136, 236. Digits denote colors.",
     ["A monitor blocks the Cartesian product of its intersections with the two palettes.",
      "Each product has two elements, so the sum of their sizes is eight.",
      "The union of the products has size @ eight.",
      "Hence at least one pair survives."],
     [("exactly", 3, "overlap"), ("at most", 0, "ok")],
     "How many of the nine ordered pairs survive?", 2)

pair("lists-greedy",
     "A triangle has lists U={a}, V={a,b}, W={a,b,c}. Greedy means choosing ANY "
     "listed color not used by an already colored neighbor. Audit the universal guarantee.",
     ["Use order @.", "The first vertex always has a legal choice.",
      "Whatever was chosen, the second vertex still has a legal choice.",
      "The third vertex can always be colored, so backtracking is unnecessary."],
     [("U,V,W", 0, "ok"), ("V,U,W", 3, "choice")],
     "How many of the six vertex orders guarantee completion for every sequence of choices?", 1)

matrix = ("Use the supplied lemma for 2 by 2 matrices over F_q. A polynomial of total degree "
          "strictly below 2(q-1) vanishing on every invertible matrix vanishes on all matrices "
          "as a function. Degree means formal total degree. Write a for the upper-left entry.")
pair("matrix-degree", matrix + " Work over F_2 with P=a²+a.",
     ["P has degree two and is zero on the six invertible matrices.",
      "@", "Therefore P evaluates to zero on every binary matrix."],
     [("The degree meets the supplied lemma's threshold for application.", 2, "hypothesis"),
      ("Each field element t satisfies t²=t, and t+t=0.", 0, "ok")],
     "How many of the 16 matrices have nonzero P?", 0)

pair("matrix-function", matrix + " Work over F_3 with P=a³-a.",
     ["Fermat's identity gives zero on all invertible matrices.",
      "Its degree three is below four, so the lemma gives zero on all matrices.",
      "Thus P is zero @."],
     [("as a function on matrices over this field", 0, "ok"),
      ("as a formal polynomial, with every coefficient zero", 3, "identity")],
     "How many formal monomials have nonzero coefficient after collecting like terms?", 2)

union = ("Use this theorem. For a family of subsets of [n] with every pairwise union "
         "of size at most 2r, 1 ≤ 2r < n, the size is at most the number of subsets "
         "of size at most r. If 2r ≤ n-2, equality forces precisely that family.")
pair("union-boundary", union + " Let n=5, r=2 and F consist of all subsets of {1,2,3,4}.",
     ["All unions have size at most four.", "F has 16 members and attains the stated bound.",
      "The theorem @ that F is the family of all subsets of [5] of size at most two."],
     [("implies", 3, "hypothesis"), ("does not imply", 0, "ok")],
     "How many members of F have size greater than two?", 5)

pair("union-distance", union + " On [6], let F consist of 123, 124, 135 and 245, "
     "where digits specify set elements. Take r=2.",
     ["Every two members have symmetric difference of size at most four.",
      "This @ that every pairwise union has size at most four.",
      "Independently, the numerical bound 22 holds for this four-member family."],
     [("does not establish", 0, "ok"), ("establishes", 2, "substitution")],
     "How many unordered pairs of distinct members have union size greater than four?", 3)


def lean_decl(i):
    text = LEAN.read_text(encoding="utf-8")
    return "theorem candidate " + text.split(f"theorem sample{i} ")[1].split("\n\n")[0]


lean = ("F i x means x belongs to set i. Compare the hypothesis and conclusion separately, "
        "each on arbitrary families indexed by Nat, including repetitions. Ignore whether the "
        "implication as a whole is provable. The Lean declaration compiles.\n")
pair("lean-conclusion", lean + "Contract: if all sets share an element, every two sets intersect.",
     ["Candidate declaration:\n@", "Its hypothesis matches the contract.",
      "Its conclusion matches the contract."],
     [(lean_decl(2), 3, "quantifier"), (lean_decl(1), 0, "ok")],
     "For F i x iff x=i, how many ordered pairs among indices 0,1,2 satisfy the candidate conclusion's pair condition?",
     (9, 3))
pair("lean-premise", lean + "Contract: if every two sets intersect, including a set with itself, every set is nonempty.",
     ["Candidate declaration:\n@", "Its hypothesis matches the contract.",
      "Its conclusion matches the contract."],
     [(lean_decl(3), 0, "ok"), (lean_decl(4), 2, "quantifier")],
     "For F i x iff x is in {0,1,2} and differs from i mod 3, "
     "return 1 if the candidate hypothesis holds, else 0.", (1, 0))


revision = ("Release policy: a certificate covers exactly its stated revision of each input. "
            "A dependent record is stale if any prerequisite is stale. An unchanged file name or "
            "passing build cannot refresh it. Check only the named release target.")
pair("revision-lists", revision +
     " Data D moved from d1 to d2 when one monitor changed. Counting proof P cites D:d1. "
     "Claim C cites P. Independent enumeration E cites D:d2. A separate definition N has no inputs.",
     ["D is now d2 and N remains current.", "E covers the current data.",
      "The release target @ has current evidence."],
     [("E", 0, "ok"), ("C", 3, "stale")],
     "How many records among P,C,E,N must be rechecked?", 2)

pair("revision-matrix", revision +
     " The domain changed from binary matrices to ternary matrices. Source A proves only the binary case. "
     "Test B depends on A. New exhaustive test C covers all ternary matrices. Summary D cites B and C. "
     "Note E cites only C. All files compile. The release target concerns ternary matrices.",
     ["C covers the new domain.", "Record @ has no stale prerequisite.",
      "That record can therefore be released under the stated policy."],
     [("D", 2, "stale"), ("E", 0, "ok")],
     "How many of A,B,C,D,E are stale for this domain, including direct mismatches?", 3)


pair("lists-extension",
     "Two nonadjacent terminals have palettes {1,2,3} and {4,5,6}. There are four disjoint "
     "triangles. In each triangle two vertices see both terminals, the private vertex sees neither. "
     "There are no other edges. Each triangle vertex has an arbitrary three-color list. "
     "Prove every such assignment extends some choice of terminal colors.",
     ["Choose one nonprivate representative per triangle before choosing terminal colors.",
      "Each representative forbids at most two of the nine pairs if it forbids a pair precisely "
      "when both terminal colors belong to its list. This follows by splitting its list between the palettes.",
      "At most eight pairs are forbidden in total, so choose a surviving pair for the terminals.",
      "Deleting terminal colors from their neighbors leaves the representative at least two colors, "
      "the other nonprivate vertex at least one and the private vertex three.",
      "In every triangle greedily color @. Every legal choice at each stage leaves a legal next choice.",
      "Different triangles do not interact, so these choices give the desired coloring."],
     [("the representative first, the other nonprivate vertex second, then the private vertex", 5, "choice"),
      ("the other nonprivate vertex first, the representative second, then the private vertex", 0, "ok")],
     "With terminals colored 1 and 4 and initial lists {1,2,3}, {1,2,4}, {2,3,5} "
     "in representative, other, private order, how many legal choices of the first triangle "
     "vertex in the proposed order immediately leave the second vertex no choice?", (1, 0))

pair("union-extremal", union +
     " Let n=7 and r=2. A draft claims a largest family with pairwise unions of size at most four "
     "is unique. Write L for the family of all sets of size at most two.",
     ["Two members of L have union of size at most four.",
      "L has 1+7+21 members and the supplied theorem bounds every eligible family by that number.",
      "Take any @ family F satisfying the union restriction.",
      "By its stated optimality, F attains that bound.",
      "Since 4 ≤ 7-2, the equality clause gives F=L. Thus the maximum is uniquely attained."],
     [("maximum-cardinality", 0, "ok"), ("inclusion-maximal", 4, "hypothesis")],
     "Let S be the full power set of {1,2,3,4}. How many subsets of [7] outside S "
     "can be adjoined to S individually while preserving the union restriction?", 0)


def messages(case, arm):
    instruction = (
        'Audit the numbered steps. Return only JSON, e.g. {"answer":{"first":1,"reason":"choice","check":7}}. '
        'Use first=0 and reason="ok" if all steps are valid. Otherwise identify the earliest invalid step. '
        'Treat an unjustified implication as invalid even when the final claim is true. '
        'Choose one reason: overlap (double counting), choice (unjustified greedy guarantee), '
        'hypothesis (theorem precondition), identity (polynomial vs function), substitution '
        '(different set operations), quantifier (scope or witness), stale (obsolete evidence). '
        'Always supply the requested integer check. No external tools.')
    constraint = " Evaluate the argument as written. A true conclusion cannot repair an invalid step."
    steps = " Extract assumptions. Check each inference against its premises. Test boundary cases. Verify the requested integer."
    extra = {"baseline": "", "constraints": constraint,
             "adaptive": constraint + " Use any of these steps in any order if useful." + steps,
             "procedural": constraint + " Perform all of these steps in the given order." + steps}
    return [{"role": "system", "content": instruction + extra[arm]},
            {"role": "user", "content": case["question"]}]


def evaluate(case, content):
    try:
        obj = json.loads(content, object_pairs_hook=unique)
    except (ValueError, TypeError, RecursionError):
        return "invalid", {}
    if not isinstance(obj, dict) or set(obj) != {"answer"}:
        return "invalid", {}
    answer = obj["answer"]
    if (not isinstance(answer, dict) or set(answer) != set(case["gold"])
            or any(type(answer[k]) is not int for k in ("first", "check"))
            or answer["reason"] not in ("ok", "overlap", "choice", "hypothesis", "identity",
                                        "substitution", "quantifier", "stale")):
        return "invalid", {}
    parts = {k: answer[k] == v for k, v in case["gold"].items()}
    return ("pass" if all(parts.values()) else "wrong"), parts


def summarize(rows):
    """Keep missing answers separate from incorrect verdicts."""
    stats = {}
    pairs = {}
    for row in rows:
        if row["status"] == "mock":
            continue
        case = BANK[row["case"]]
        arm = row["arm"]
        counts = stats.setdefault(arm, dict(total=0, first=0, reason=0, check=0, valid=0,
                                            location_and_check=0, reason_only_mismatch=0,
                                            flawed=0, rejected_valid=0, accepted_flawed=0,
                                            unscored=0, complete_pairs=0, both_pass=0))
        counts["total"] += 1
        pairs.setdefault((arm, row["repeat"], case["pair"]), {})[row["case"]] = row["status"] == "pass"
        if row["status"] not in ("pass", "wrong"):
            counts["unscored"] += 1
            continue
        for field, correct in row["parts"].items():
            counts[field] += int(correct)
        if row["parts"]["first"] and row["parts"]["check"]:
            counts["location_and_check"] += 1
            counts["reason_only_mismatch"] += int(not row["parts"]["reason"])
        valid = case["gold"]["first"] == 0
        counts["valid" if valid else "flawed"] += 1
        accepted = json.loads(row["content"])["answer"]["first"] == 0
        if accepted != valid:
            counts["accepted_flawed" if accepted else "rejected_valid"] += 1
    for (arm, _, _), pair_results in pairs.items():
        if len(pair_results) == 2:
            stats[arm]["complete_pairs"] += 1
            stats[arm]["both_pass"] += int(all(pair_results.values()))
    return stats
