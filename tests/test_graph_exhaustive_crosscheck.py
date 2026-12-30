"""Independent exhaustive cross-validation of finite_graph_check on all labeled simple graphs.

Uses a completely independent union-find + triple-enumeration reference implementation
(never reusing ProofForge's own graph helpers) to verify connectivity, bridges,
cut vertices, vertex triangle cover, and edge triangle cover across every labeled
undirected simple graph on n=1..5 vertices (1,099 graphs in default CI) and
optionally n=6 (32,768 graphs, 33,867 total) when PROOFFORGE_SLOW_TESTS=1.
"""

from __future__ import annotations

import os
import sys
import unittest
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofforge.finite_graph import finite_graph_check  # noqa: E402


def _uf_components(n: int, edges: list[tuple[int, int]], *, skip_vertex: int | None = None) -> int:
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for u, v in edges:
        if u == skip_vertex or v == skip_vertex:
            continue
        union(u, v)

    roots = {find(v) for v in range(n) if v != skip_vertex}
    return len(roots)


def _independent_oracle(n: int, edges: list[tuple[int, int]]) -> dict[str, object]:
    edge_set = set(edges)
    base_cc = _uf_components(n, edges)
    connected = base_cc == 1

    bridges: list[list[int]] = []
    for idx, e in enumerate(edges):
        rem = edges[:idx] + edges[idx + 1 :]
        if _uf_components(n, rem) > base_cc:
            bridges.append([e[0], e[1]])

    cuts: list[int] = []
    if n > 2:
        for v in range(n):
            if _uf_components(n, edges, skip_vertex=v) > base_cc:
                cuts.append(v)

    tri_vertices: set[int] = set()
    tri_edges: set[tuple[int, int]] = set()
    for a, b, c in combinations(range(n), 3):
        if (a, b) in edge_set and (a, c) in edge_set and (b, c) in edge_set:
            tri_vertices.update((a, b, c))
            tri_edges.update(((a, b), (a, c), (b, c)))

    all_v_tri = len(tri_vertices) == n
    all_e_tri = all(e in tri_edges for e in edges)
    return {
        "connected": connected,
        "bridges": bridges,
        "cut_vertices": cuts,
        "all_vertices_in_triangle": all_v_tri,
        "all_edges_in_triangle": all_e_tri,
    }


class ExhaustiveGraphCrossCheckTests(unittest.TestCase):
    def _verify_all_graphs_for_n(self, n: int) -> int:
        all_edges = list(combinations(range(n), 2))
        m = len(all_edges)
        total = 1 << m
        for mask in range(total):
            edges = [all_edges[i] for i in range(m) if (mask >> i) & 1]
            expected = _independent_oracle(n, edges)
            rec = finite_graph_check(
                {
                    "operation": "triangle_cover_and_bridges",
                    "n": n,
                    "edges": [[u, v] for u, v in edges],
                }
            )
            self.assertEqual(rec["execution_status"], "ok")
            r = rec["result"]
            self.assertEqual(r["is_connected"], expected["connected"], f"n={n} edges={edges}")
            self.assertEqual(r["bridges"], expected["bridges"], f"n={n} edges={edges}")
            self.assertEqual(r["cut_vertices"], expected["cut_vertices"], f"n={n} edges={edges}")
            self.assertEqual(
                r["all_vertices_in_triangle"],
                expected["all_vertices_in_triangle"],
                f"n={n} edges={edges}",
            )
            self.assertEqual(
                r["all_edges_in_triangle"],
                expected["all_edges_in_triangle"],
                f"n={n} edges={edges}",
            )
        return total

    def test_exhaustive_n_1_to_5(self):
        checked = sum(self._verify_all_graphs_for_n(n) for n in range(1, 6))
        self.assertEqual(checked, 1 + 2 + 8 + 64 + 1024)

    @unittest.skipUnless(
        os.environ.get("PROOFFORGE_SLOW_TESTS") == "1",
        "set PROOFFORGE_SLOW_TESTS=1 to run full n=6 (32,768 graphs) cross-validation",
    )
    def test_exhaustive_n_6_slow(self):
        checked = self._verify_all_graphs_for_n(6)
        self.assertEqual(checked, 32768)


if __name__ == "__main__":
    unittest.main()
