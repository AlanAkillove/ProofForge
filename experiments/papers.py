"""Paper-inspired finite instances. No paper text or answer keys enter messages."""
from functools import lru_cache
from itertools import combinations, permutations
from math import prod
from pathlib import Path
import json

from .pilot import unique

BANK = Path(__file__).with_name("paper_cases.json")
SOURCES = {
    "match": "2609.26006", "strong": "2612.00031", "independent": "2609.16357",
    "sumfree": "2611.38923", "permanent": "2609.27911", "progression": "2606.24139",
    "forcing": "2610.03892", "upper": "2612.09553",
}
RULES = {
    "match": "Return a string of ABC colors in vertex order. Respect fixed colors and realize exactly the listed counts of unordered endpoint color pairs across all edges.",
    "strong": "Return one color per edge in the given order as an integer array, using colors 1 through k. Two edges must differ if they meet or an endpoint of one is adjacent to an endpoint of the other.",
    "independent": "Return an array of exactly k distinct vertices with no edge between them such that every other vertex has a neighbor in the array.",
    "sumfree": "Return an array of k distinct values from A with no x+y=z among the chosen values. Allow x=y in checking violations.",
    "permanent": "Each row of M sums to b. For P=M/b return the integer b^n times the permanent of P. Permanent sums products over permutations without signs.",
    "progression": "Form H from all subset sums of A including zero. Return [start,step] for k consecutive terms of an arithmetic progression in H with positive integer step.",
    "forcing": "Return k distinct starting vertices as an array. In the square graph (distinct vertices adjacent iff original distance at most two), repeatedly let any marked vertex with exactly one unmarked neighbor mark that neighbor. All vertices must eventually be marked.",
    "upper": "Return k distinct vertices as an array dominating the graph (every outside vertex has a selected neighbor). Removing any one selected vertex must destroy domination.",
}


def messages(case, arm):
    kind, data = case["family"], case["data"]
    question = RULES[kind]
    if "edges" in data:
        question += " The graph is simple and undirected with vertices 0 through n-1."
    if kind != "permanent":
        question += " Return null if impossible."
    common = "Return only JSON with one field, e.g. {\"answer\": [1,2]}. Use the requested type. No tools."
    constraint = "Respect all stated conditions. A failed attempt alone does not establish impossibility."
    steps = "List the constraints. Examine boundary cases. Construct a candidate or exclude all possibilities. Check the result against the input."
    extra = {"baseline": "", "constraints": constraint,
             "adaptive": constraint + " Use these steps in any order if useful. " + steps,
             "procedural": constraint + " Perform all these steps in order. " + steps}[arm]
    return [{"role": "system", "content": common + " " + extra},
            {"role": "user", "content": question + "\n" + json.dumps(data, sort_keys=True)}]


def adjacency(data, square=False):
    adj = [set() for _ in range(data["n"])]
    for a, b in data["edges"]:
        adj[a].add(b)
        adj[b].add(a)
    if square:
        return [ns.union(*(adj[w] for w in ns)) - {v} for v, ns in enumerate(adj)]
    return adj


def check(kind, d, x):
    """Direct certificate checks, independent of the bank generator."""
    if kind == "permanent":
        return x == sum(prod(row[j] for row, j in zip(d["M"], p))
                        for p in permutations(range(d["n"])))
    if kind == "match":
        if len(x) != d["n"] or set(x) - set("ABC"):
            return False
        pairs = ["".join(sorted([x[a], x[b]])) for a, b in d["edges"]]
        return all(x[int(i)] == c for i, c in d["fixed"].items()) and all(
            pairs.count(pair) == count for pair, count in d["counts"].items())
    k = d["k"]
    if kind == "strong":
        adj = adjacency(d)
        edges = d["edges"]
        return (len(x) == len(edges) and all(1 <= c <= k for c in x)
                and all(x[i] != x[j] or all(u != v and u not in adj[v]
                        for u in edges[i] for v in edges[j])
                        for i, j in combinations(range(len(x)), 2)))
    if kind == "progression":
        sums = {0}
        for a in d["A"]:
            sums |= {v + a for v in sums}
        return len(x) == 2 and x[1] > 0 and all(x[0]+i*x[1] in sums for i in range(k))
    selected = set(x)
    if len(x) != k or len(selected) != k:
        return False
    if kind == "sumfree":
        return selected <= set(d["A"]) and all(a+b not in selected for a in x for b in x)
    vertices = set(range(d["n"]))
    if not selected <= vertices:
        return False
    adj = adjacency(d, kind == "forcing")
    if kind == "forcing":
        while selected != vertices:
            new = set().union(*(adj[v]-selected for v in selected if len(adj[v]-selected) == 1))
            if not new:
                return False
            selected |= new
        return True
    if not all(adj[v] & selected for v in vertices-selected):
        return False
    if kind == "independent":
        return all(not adj[v] & selected for v in selected)
    if kind == "upper":
        return all(any((adj[w] | {w}) & selected == {v} for w in vertices) for v in selected)
    raise ValueError(kind)


def grade(case, content):
    try:
        obj = json.loads(content, object_pairs_hook=unique)
    except (TypeError, ValueError, RecursionError):
        return "invalid"
    if not isinstance(obj, dict) or set(obj) != {"answer"}:
        return "invalid"
    x = obj["answer"]
    kind = case["family"]
    if x is None and kind != "permanent":
        return "pass" if case["reference"] is None else "wrong"
    if kind == "match":
        valid = isinstance(x, str)
    elif kind == "permanent":
        valid = type(x) is int
    else:
        valid = isinstance(x, list) and all(type(i) is int for i in x)
    if not valid:
        return "invalid"
    return "pass" if check(kind, case["data"], x) else "wrong"


@lru_cache
def load():
    return json.loads(BANK.read_bytes())


def paired_scores(rows):
    """Count complete contrast pairs. A constant null predictor gets zero."""
    groups = {}
    for row in rows:
        if row["status"] == "mock":
            continue
        case = load()[row["case"]]
        key = (row["arm"], row["repeat"], case["pair"])
        groups.setdefault(key, {})[row["case"]] = row["status"] == "pass"
    scores = {}
    for (arm, _, pair), results in groups.items():
        if len(results) == 2:
            family = pair.rsplit("-", 1)[0]
            stats = scores.setdefault(arm, {}).setdefault(family, {"both_pass": 0, "complete": 0})
            stats["complete"] += 1
            stats["both_pass"] += int(all(results.values()))
    return scores
