"""Generate deterministic paired items with exact finite reference searches."""
import json
import random
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

from .papers import SOURCES, check

SEED = 20261224


def graph(n, extra):
    edges = [(i, i+1) for i in range(n-1)] + [(0, n-1)] + extra
    return dict(n=n, edges=edges)


def strong(d, k):
    # Color the squared line graph. Rename colors in order of first use.
    edges = list(map(set, d["edges"]))
    near = [{j for j, f in enumerate(edges) if e & f} for e in edges]
    conflicts = [set.union(*(near[j] for j in ns)) for ns in near]
    order = sorted(range(len(edges)), key=lambda i: -len(conflicts[i]))
    colors = [0]*len(edges)

    def search(i, used):
        if i == len(order):
            return colors.copy()
        v = order[i]
        forbidden = {colors[w] for w in conflicts[v]}
        for c in range(1, min(k, used+1)+1):
            if c not in forbidden:
                colors[v] = c
                found = search(i+1, max(c, used))
                if found:
                    return found
                colors[v] = 0
        return None
    return search(0, 0)


def vertex_sets(kind, d):
    n = d["n"]
    neighbors = [1 << i for i in range(n)]
    for a, b in d["edges"]:
        neighbors[a] |= 1 << b
        neighbors[b] |= 1 << a

    def cover(mask):
        result = 0
        for i in range(n):
            if mask >> i & 1:
                result |= neighbors[i]
        return result

    full = (1 << n)-1
    squared = [cover(mask) for mask in neighbors]
    for mask in range(1, full+1):
        s = [i for i in range(n) if mask >> i & 1]
        if kind == "forcing":
            marked = mask
            while marked != full:
                for i in range(n):
                    free = squared[i] & ~marked
                    if marked >> i & 1 and free and free & (free-1) == 0:
                        marked |= free
                        break
                else:
                    break
            if marked == full:
                yield s
        elif cover(mask) == full:
            if kind == "upper" and all(cover(mask ^ (1 << v)) != full for v in s):
                yield s
            if kind == "independent" and all(not (mask >> a & mask >> b & 1) for a, b in d["edges"]):
                yield s


def optimum(kind, d):
    if kind == "strong":
        for k in range(1, len(d["edges"])+1):
            colors = strong(d, k)
            if colors:
                return k, colors
    if kind == "sumfree":
        for k in range(len(d["A"]), 0, -1):
            for s in combinations(d["A"], k):
                if not any(z-a in s for z in s for a in s):
                    return k, list(s)
    if kind == "progression":
        a = d["A"]
        sums = {sum(s) for i in range(len(a)+1) for s in combinations(a, i)}
        best = 0
        for start, second in combinations(sorted(sums), 2):
            step = second-start
            if start-step in sums:
                continue
            k = 2
            while start+k*step in sums:
                k += 1
            if k > best:
                best, witness = k, [start, step]
        return best, witness
    choose = max if kind == "upper" else min
    witness = choose(vertex_sets(kind, d), key=len)
    return len(witness), witness


def matching(d):
    # Index all colorings by their edge-type histogram and second vertex color.
    groups = {}
    for tail in product("ABC", repeat=d["n"]-1):
        s = "A" + "".join(tail)
        hist = Counter("".join(sorted((s[a], s[b]))) for a, b in d["edges"])
        if len(hist) == 6:
            groups.setdefault(tuple(sorted(hist.items())), {})[s[1]] = s
    for hist, by_color in sorted(groups.items()):
        if len(by_color) == 2:
            yes = min(by_color)
            no = next(c for c in "ABC" if c not in by_color)
            return [(dict(d, counts=dict(hist), fixed={"0": "A", "1": c}), by_color.get(c))
                    for c in (yes, no)]
    raise ValueError("no matched pair")


def permanent(m):
    @lru_cache
    def expand(i, columns):
        if not columns:
            return 1
        return sum(m[i][c]*expand(i+1, tuple(j for j in columns if j != c)) for c in columns)
    return expand(0, tuple(range(len(m))))


def build():
    rng = random.Random(SEED)
    graphs = [graph(7, [(0, 3), (1, 5)]), graph(8, [(0, 3), (1, 6), (2, 5)]),
              graph(9, [(0, 4), (2, 7), (3, 6)])]
    tripods = []
    for lengths in [(1, 2, 4), (2, 3, 4), (3, 3, 5)]:
        edges = []
        for length in lengths:
            parent = 0
            for _ in range(length):
                edges.append((parent, len(edges)+1))
                parent = len(edges)
        tripods.append(dict(n=len(edges)+1, edges=edges))
    families = {
        "match": graphs,
        "strong": [graph(8, []), graph(8, [(0, 3)]), graph(9, [(1, 5), (3, 7)])],
        "independent": graphs,
        "sumfree": [dict(A=sorted(rng.sample(range(1, 2*n), n))) for n in [9, 11, 13]],
        "progression": [dict(A=sorted(rng.sample(range(3, 50), n))) for n in [4, 5, 6]],
        "permanent": [dict(n=n, b=5) for n in [4, 5, 6]],
        "forcing": [graph(7, [(1, 4)]), graph(9, [(0, 3), (4, 8)]), graph(10, [(2, 7), (3, 8)])],
        "upper": tripods,
    }
    bank = {}
    for kind, inputs in families.items():
        for i, d in enumerate(inputs, 1):
            if kind == "match":
                pair = matching(d)
            elif kind == "permanent":
                n = d["n"]
                while True:
                    m = [[0]*n for _ in range(n)]
                    for row in m:
                        for _ in range(d["b"]):
                            row[rng.randrange(n)] += 1
                    altered = [m[0][1:] + m[0][:1]] + m[1:]
                    p, q = permanent(m), permanent(altered)
                    if p and q and p != q:
                        break
                pair = [(dict(d, M=m), p), (dict(d, M=altered), q)]
            else:
                k, witness = optimum(kind, d)
                delta = -1 if kind in ("independent", "forcing", "strong") else 1
                pair = [(dict(d, k=k), witness), (dict(d, k=k+delta), None)]
            rng.shuffle(pair)
            for suffix, (data, answer) in zip("ab", pair):
                if answer is not None and not check(kind, data, answer):
                    raise ValueError((kind, i, answer))
                bank[f"{kind}-{i}{suffix}"] = dict(
                    family=kind, pair=f"{kind}-{i}", source=SOURCES[kind], seed=SEED,
                    split="holdout" if kind in ("forcing", "upper") else "dev",
                    data=data, reference=answer)
    return bank


if __name__ == "__main__":
    import sys
    Path(sys.argv[1]).write_text("{\n"+",\n".join(
        f'  "{k}": '+json.dumps(v, sort_keys=True) for k, v in build().items())+"\n}\n",
        encoding="utf-8", newline="\n")
