#!/usr/bin/env python3
"""Exact counterexample search for R(3,3) <= 6."""

from __future__ import annotations

from itertools import combinations


VERTICES = range(6)
EDGES = list(combinations(VERTICES, 2))
TRIANGLES = list(combinations(VERTICES, 3))


def edge_index(a: int, b: int) -> int:
    if a > b:
        a, b = b, a
    return EDGES.index((a, b))


def has_monochromatic_triangle(mask: int) -> bool:
    for a, b, c in TRIANGLES:
        colors = [
            (mask >> edge_index(a, b)) & 1,
            (mask >> edge_index(a, c)) & 1,
            (mask >> edge_index(b, c)) & 1,
        ]
        if colors[0] == colors[1] == colors[2]:
            return True
    return False


def main() -> int:
    counterexamples = []
    total = 1 << len(EDGES)
    for mask in range(total):
        if not has_monochromatic_triangle(mask):
            counterexamples.append(mask)
    print(f"vertices=6")
    print(f"edges={len(EDGES)}")
    print(f"colorings_checked={total}")
    print(f"counterexamples={len(counterexamples)}")
    if counterexamples:
        print(f"first_counterexample_mask={counterexamples[0]}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
