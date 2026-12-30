"""Deterministic finite graph verification primitives (Case A & Case D)."""

from __future__ import annotations

from itertools import combinations
import time
from typing import Any

from .contracts import (
    MAX_WITNESSES,
    SCHEMA_VERSION,
    EvidenceLedger,
    build_evidence_record,
    canonical_digest,
    check_request_size,
)

MAX_SIMPLE_GRAPH_VERTICES = 128
MAX_COMPLETE_COLORING_VERTICES = 20
MAX_WALL_SECONDS = 2.0

_COMMON_KEYS = frozenset(
    {
        "schema_version",
        "operation",
        "draft_sha256",
        "source_kind",
        "claim_id",
        "target_claim",
        "timeout_seconds",
    }
)

_OP_ALLOWED_KEYS: dict[str, frozenset[str]] = {
    "count_monochromatic_triangles": _COMMON_KEYS | {"n", "coloring", "vertex"},
    "validate_k6_bound": _COMMON_KEYS | {"n", "min_count", "enumerate", "coloring"},
    "is_connected": _COMMON_KEYS | {"n", "edges"},
    "triangle_cover": _COMMON_KEYS | {"n", "edges"},
    "bridges_and_edge_deletion": _COMMON_KEYS | {"n", "edges", "delete_edge"},
    "cut_vertices_and_vertex_deletion": _COMMON_KEYS | {"n", "edges", "delete_vertex"},
    "triangle_cover_and_bridges": _COMMON_KEYS | {"n", "edges", "delete_edge", "delete_vertex"},
}


class _BudgetTimeoutError(Exception):
    pass


def _is_strict_int(val: Any) -> bool:
    return type(val) is int


def _resolve_deadline(payload: dict[str, Any]) -> tuple[float | None, str | None]:
    raw_timeout = payload.get("timeout_seconds")
    if raw_timeout is None:
        return time.monotonic() + MAX_WALL_SECONDS, None
    if isinstance(raw_timeout, bool) or not isinstance(raw_timeout, (int, float)):
        return None, "timeout_seconds must be a positive number <= 2.0."
    if raw_timeout <= 0 or raw_timeout > MAX_WALL_SECONDS:
        return None, f"timeout_seconds must be in (0, {MAX_WALL_SECONDS}]."
    return time.monotonic() + float(raw_timeout), None


def _eval_prop_literal(lit: str, properties: dict[str, bool]) -> tuple[bool | None, str | None]:
    if not isinstance(lit, str) or not lit.strip():
        return None, "Predicate literal must be a non-empty string."
    neg = False
    name = lit.strip()
    if name.startswith("not "):
        neg = True
        name = name[4:].strip()
    if name not in properties:
        return None, f"Unknown predicate {name!r}; available: {sorted(properties.keys())}."
    val = properties[name]
    return (not val if neg else val), None


def _evaluate_target_claim(
    target_claim: Any,
    properties: dict[str, bool],
) -> tuple[str | None, dict[str, Any] | None, str | None]:
    """Layer 2: deterministically evaluate a structured target_claim against Layer 1 properties."""
    if not isinstance(target_claim, dict):
        return None, None, "target_claim must be a JSON object with 'assumptions' and 'conclusion'."
    unknown = sorted(set(target_claim.keys()) - {"assumptions", "conclusion"})
    if unknown:
        return None, None, f"Unsupported keys in target_claim: {unknown}."
    assumptions = target_claim.get("assumptions")
    conclusion = target_claim.get("conclusion")
    if not isinstance(assumptions, list) or not isinstance(conclusion, str):
        return None, None, "target_claim requires 'assumptions' (list[str]) and 'conclusion' (str)."

    unsatisfied: list[str] = []
    satisfied: list[str] = []
    for pred in assumptions:
        val, err = _eval_prop_literal(pred, properties)
        if err is not None:
            return None, None, err
        if val:
            satisfied.append(pred)
        else:
            unsatisfied.append(pred)

    conc_val, err = _eval_prop_literal(conclusion, properties)
    if err is not None:
        return None, None, err

    if unsatisfied:
        return (
            "inapplicable",
            {
                "applicability": "premise_not_satisfied",
                "target_claim": target_claim,
                "satisfied_assumptions": satisfied,
                "unsatisfied_assumptions": unsatisfied,
                "conclusion_holds": conc_val,
            },
            None,
        )

    if not conc_val:
        return (
            "refutes",
            {
                "applicability": "applicable",
                "target_claim": target_claim,
                "satisfied_assumptions": satisfied,
                "unsatisfied_assumptions": [],
                "conclusion_holds": False,
            },
            None,
        )

    return (
        "illustrates",
        {
            "applicability": "applicable",
            "target_claim": target_claim,
            "satisfied_assumptions": satisfied,
            "unsatisfied_assumptions": [],
            "conclusion_holds": True,
        },
        None,
    )


def _reject(
    *,
    query: dict[str, Any],
    input_digest: str,
    domain: dict[str, Any],
    error_code: str,
    message: str,
    draft_sha256: str | None,
    source_kind: str | None,
    claim_id: str | None,
    ledger: EvidenceLedger | None,
) -> dict[str, Any]:
    return build_evidence_record(
        query=query,
        input_digest=input_digest,
        domain=domain,
        execution_status="rejected",
        error_code=error_code,
        message=message,
        draft_sha256=draft_sha256,
        source_kind=source_kind,
        claim_id=claim_id,
        result={"checked_count": 0},
        ledger=ledger,
    )


def _parse_simple_graph(n: Any, edges: Any) -> tuple[dict[int, set[int]], list[tuple[int, int]], str | None]:
    if not _is_strict_int(n) or n < 1:
        return {}, [], "n must be a positive integer."
    if n > MAX_SIMPLE_GRAPH_VERTICES:
        return {}, [], f"OUT_OF_BUDGET:n exceeds {MAX_SIMPLE_GRAPH_VERTICES}."
    if not isinstance(edges, list):
        return {}, [], "edges must be a list of [u, v] pairs."

    adj: dict[int, set[int]] = {i: set() for i in range(n)}
    seen: set[tuple[int, int]] = set()
    normalized: list[tuple[int, int]] = []
    for item in edges:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            return {}, [], "Each edge must be a [u, v] pair."
        u, v = item[0], item[1]
        if not (_is_strict_int(u) and _is_strict_int(v)):
            return {}, [], "Edge endpoints must be strict integers."
        if not (0 <= u < n and 0 <= v < n):
            return {}, [], f"Edge endpoint out of range [0, {n - 1}]."
        if u == v:
            return {}, [], "Self-loops are not allowed in a simple graph."
        e = (u, v) if u < v else (v, u)
        if e in seen:
            return {}, [], f"Duplicate edge {list(e)}."
        seen.add(e)
        normalized.append(e)
        adj[u].add(v)
        adj[v].add(u)
    normalized.sort()
    return adj, normalized, None


def _components(
    n: int,
    adj: dict[int, set[int]],
    *,
    ignore_edge: tuple[int, int] | None = None,
    ignore_vertex: int | None = None,
) -> list[list[int]]:
    visited: set[int] = set()
    if ignore_vertex is not None:
        visited.add(ignore_vertex)
    comps: list[list[int]] = []
    for start in range(n):
        if start in visited:
            continue
        comp: list[int] = []
        stack = [start]
        visited.add(start)
        while stack:
            curr = stack.pop()
            comp.append(curr)
            for nb in adj[curr]:
                if nb in visited:
                    continue
                if ignore_edge is not None:
                    e = (curr, nb) if curr < nb else (nb, curr)
                    if e == ignore_edge:
                        continue
                visited.add(nb)
                stack.append(nb)
        comp.sort()
        comps.append(comp)
    return comps


def _parse_complete_coloring(n: Any, coloring: Any) -> tuple[dict[tuple[int, int], int], str | None]:
    if not _is_strict_int(n) or n < 3:
        return {}, "n must be an integer >= 3."
    if n > MAX_COMPLETE_COLORING_VERTICES:
        return {}, f"OUT_OF_BUDGET:n exceeds {MAX_COMPLETE_COLORING_VERTICES}."
    expected_edges = n * (n - 1) // 2
    if not isinstance(coloring, list) or len(coloring) != expected_edges:
        return {}, f"coloring must contain exactly {expected_edges} edges for K_{n}."

    edge_colors: dict[tuple[int, int], int] = {}
    for item in coloring:
        if not isinstance(item, dict):
            return {}, "Each coloring entry must be an object."
        edge = item.get("edge")
        color = item.get("color")
        if not isinstance(edge, list) or len(edge) != 2 or not all(_is_strict_int(x) for x in edge):
            return {}, "Each edge must be a list of two strict integers."
        if not _is_strict_int(color) or color not in (0, 1):
            return {}, "Each color must be strict integer 0 or 1."
        u, v = edge
        if not (0 <= u < n and 0 <= v < n) or u == v:
            return {}, f"Invalid edge endpoints {edge} for K_{n}."
        key = (u, v) if u < v else (v, u)
        if key in edge_colors:
            return {}, f"Duplicate edge {list(key)}."
        edge_colors[key] = color
    return edge_colors, None


def _enumerate_k6(min_count: int, *, deadline: float | None = None) -> tuple[dict[str, Any], list[Any]]:
    edges = list(combinations(range(6), 2))
    triangles = [
        sum(1 << edges.index(e) for e in combinations(t, 2))
        for t in combinations(range(6), 3)
    ]
    hist = [0] * 21
    witnesses: list[Any] = []
    for mask in range(1 << len(edges)):
        if deadline is not None and (mask & 1023) == 0 and time.monotonic() > deadline:
            raise _BudgetTimeoutError("Wall-clock time budget exceeded during K6 enumeration.")
        cnt = sum((mask & t) in (0, t) for t in triangles)
        hist[cnt] += 1
        if cnt < min_count and len(witnesses) < MAX_WITNESSES:
            witnesses.append(
                {
                    "monochromatic_triangles": cnt,
                    "coloring": [
                        {"edge": list(e), "color": (mask >> i) & 1}
                        for i, e in enumerate(edges)
                    ],
                }
            )
    nonzero_hist = {str(i): c for i, c in enumerate(hist) if c}
    min_observed = min(i for i, c in enumerate(hist) if c)
    return (
        {
            "checked_count": 1 << len(edges),
            "min_count_requested": min_count,
            "min_monochromatic_triangles_observed": min_observed,
            "bound_holds": min_observed >= min_count,
            "histogram": nonzero_hist,
            "counterexample_count": sum(c for i, c in enumerate(hist) if i < min_count),
        },
        witnesses,
    )


def _triangle_cover_stats(n: int, adj: dict[int, set[int]], edges: list[tuple[int, int]]) -> dict[str, Any]:
    triangles: list[list[int]] = []
    for u, v in edges:
        common = adj[u] & adj[v]
        for w in common:
            if w > v:
                triangles.append([u, v, w])
    triangles.sort()

    covered_vertices: set[int] = set()
    covered_edges: set[tuple[int, int]] = set()
    for a, b, c in triangles:
        covered_vertices.update((a, b, c))
        covered_edges.add((a, b))
        covered_edges.add((a, c))
        covered_edges.add((b, c))

    uncovered_vertices = [v for v in range(n) if v not in covered_vertices]
    uncovered_edges = [list(e) for e in edges if e not in covered_edges]
    return {
        "all_vertices_in_triangle": len(uncovered_vertices) == 0,
        "all_edges_in_triangle": len(uncovered_edges) == 0,
        "vacuous_edge_cover": len(edges) == 0,
        "uncovered_vertices": uncovered_vertices,
        "uncovered_edges": uncovered_edges,
        "triangle_count": len(triangles),
        "triangles": triangles[:MAX_WITNESSES],
    }


def _find_bridges(
    n: int,
    adj: dict[int, set[int]],
    edges: list[tuple[int, int]],
    *,
    deadline: float | None = None,
) -> list[list[int]]:
    base_count = len(_components(n, adj))
    bridges: list[list[int]] = []
    for idx, e in enumerate(edges):
        if deadline is not None and (idx & 63) == 0 and time.monotonic() > deadline:
            raise _BudgetTimeoutError("Wall-clock time budget exceeded during bridge search.")
        if len(_components(n, adj, ignore_edge=e)) > base_count:
            bridges.append(list(e))
    return bridges


def _find_cut_vertices(
    n: int,
    adj: dict[int, set[int]],
    *,
    deadline: float | None = None,
) -> list[int]:
    if n <= 2:
        return []
    base_count = len(_components(n, adj))
    cuts: list[int] = []
    for v in range(n):
        if deadline is not None and (v & 31) == 0 and time.monotonic() > deadline:
            raise _BudgetTimeoutError("Wall-clock time budget exceeded during cut-vertex search.")
        if len(_components(n, adj, ignore_vertex=v)) > base_count:
            cuts.append(v)
    return cuts


def finite_graph_check(
    payload: dict[str, Any],
    *,
    ledger: EvidenceLedger | None = None,
) -> dict[str, Any]:
    """Run deterministic finite graph checks per docs/product/tool-contracts.md."""
    base_query = {"tool": "check_example", "primitive": "finite_graph_check"}
    size_err = check_request_size(payload)
    if size_err is not None:
        return _reject(
            query=base_query,
            input_digest="",
            domain={"kind": "finite_graph"},
            error_code=size_err,
            message="Request exceeds 64 KiB budget or is not JSON-serializable.",
            draft_sha256=None,
            source_kind=None,
            claim_id=None,
            ledger=ledger,
        )

    if not isinstance(payload, dict):
        return _reject(
            query=base_query,
            input_digest=canonical_digest(payload),
            domain={"kind": "finite_graph"},
            error_code="INVALID_INPUT",
            message="Payload must be a JSON object.",
            draft_sha256=None,
            source_kind=None,
            claim_id=None,
            ledger=ledger,
        )

    in_digest = canonical_digest(payload)
    draft_sha256 = payload.get("draft_sha256")
    source_kind = payload.get("source_kind")
    claim_id = payload.get("claim_id")

    if payload.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
        return _reject(
            query=base_query,
            input_digest=in_digest,
            domain={"kind": "finite_graph"},
            error_code="UNSUPPORTED",
            message="Unsupported schema_version.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            ledger=ledger,
        )

    operation = payload.get("operation")
    query = {**base_query, "operation": operation}

    if not isinstance(operation, str) or operation not in _OP_ALLOWED_KEYS:
        return _reject(
            query=query,
            input_digest=in_digest,
            domain={"kind": "finite_graph"},
            error_code="UNSUPPORTED",
            message=f"Unsupported finite_graph_check operation: {operation!r}.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            ledger=ledger,
        )

    unknown_keys = sorted(set(payload.keys()) - _OP_ALLOWED_KEYS[operation])
    if unknown_keys:
        return _reject(
            query=query,
            input_digest=in_digest,
            domain={"kind": "finite_graph"},
            error_code="INVALID_INPUT",
            message=f"Unsupported keys for operation {operation!r}: {unknown_keys}.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            ledger=ledger,
        )

    deadline, timeout_err = _resolve_deadline(payload)
    if timeout_err is not None:
        return _reject(
            query=query,
            input_digest=in_digest,
            domain={"kind": "finite_graph"},
            error_code="INVALID_INPUT",
            message=timeout_err,
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            ledger=ledger,
        )

    target_claim = payload.get("target_claim")

    # --- 1. Complete 2-colored graph operations (Case A) ---
    if operation == "count_monochromatic_triangles":
        n = payload.get("n")
        coloring = payload.get("coloring")
        edge_colors, err = _parse_complete_coloring(n, coloring)
        if err is not None:
            code = "OUT_OF_BUDGET" if err.startswith("OUT_OF_BUDGET:") else "INVALID_INPUT"
            return _reject(
                query=query,
                input_digest=in_digest,
                domain={"kind": "complete_graph_single_coloring"},
                error_code=code,
                message=err.removeprefix("OUT_OF_BUDGET:"),
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )

        vertex = payload.get("vertex")
        if vertex is not None and (not _is_strict_int(vertex) or not (0 <= vertex < n)):
            return _reject(
                query=query,
                input_digest=in_digest,
                domain={"kind": "complete_graph_vertex_local", "n": n},
                error_code="INVALID_INPUT",
                message=f"vertex must be a strict integer in [0, {n - 1}].",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )

        all_mono: list[dict[str, Any]] = []
        vertex_mono: list[dict[str, Any]] = []
        for idx, (a, b, c) in enumerate(combinations(range(n), 3)):
            if deadline is not None and (idx & 1023) == 0 and time.monotonic() > deadline:
                return _reject(
                    query=query,
                    input_digest=in_digest,
                    domain={"kind": "complete_graph_single_coloring", "n": n},
                    error_code="OUT_OF_BUDGET",
                    message="Wall-clock time budget exceeded during triangle counting.",
                    draft_sha256=draft_sha256,
                    source_kind=source_kind,
                    claim_id=claim_id,
                    ledger=ledger,
                )
            c1 = edge_colors[(a, b)]
            if c1 == edge_colors[(a, c)] == edge_colors[(b, c)]:
                tri = {"vertices": [a, b, c], "color": c1}
                all_mono.append(tri)
                if vertex is not None and vertex in (a, b, c):
                    vertex_mono.append(tri)

        props: dict[str, bool] = {
            "whole_graph_has_monochromatic_triangle": len(all_mono) > 0,
            "whole_graph_has_two_monochromatic_triangles": len(all_mono) >= 2,
        }
        if vertex is not None:
            props["vertex_has_monochromatic_triangle"] = len(vertex_mono) > 0
            domain: dict[str, Any] = {
                "kind": "complete_graph_vertex_local",
                "n": n,
                "vertex": vertex,
            }
            result: dict[str, Any] = {
                "checked_count": 1,
                "n": n,
                "vertex": vertex,
                "vertex_monochromatic_count": len(vertex_mono),
                "vertex_triangles": vertex_mono[:MAX_WITNESSES],
                "whole_graph_monochromatic_count": len(all_mono),
                "whole_graph_triangles": all_mono[:MAX_WITNESSES],
                "properties": props,
                "scope_note": (
                    "vertex_monochromatic_count applies only to triangles containing "
                    f"vertex {vertex}; it does not establish a whole-graph lower bound."
                ),
            }
            witness = vertex_mono[:MAX_WITNESSES]
        else:
            domain = {"kind": "complete_graph_single_coloring", "n": n}
            result = {
                "checked_count": 1,
                "n": n,
                "whole_graph_monochromatic_count": len(all_mono),
                "whole_graph_triangles": all_mono[:MAX_WITNESSES],
                "properties": props,
            }
            witness = all_mono[:MAX_WITNESSES]

        if target_claim is not None:
            relation, app_info, tc_err = _evaluate_target_claim(target_claim, props)
            if tc_err is not None:
                return _reject(
                    query=query,
                    input_digest=in_digest,
                    domain=domain,
                    error_code="INVALID_INPUT",
                    message=tc_err,
                    draft_sha256=draft_sha256,
                    source_kind=source_kind,
                    claim_id=claim_id,
                    ledger=ledger,
                )
            assert relation is not None and app_info is not None
            result.update(app_info)
        else:
            relation = "illustrates"
            result["applicability"] = "unassessed"

        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain=domain,
            execution_status="ok",
            coverage="decisive_witness",
            relation=relation,
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result=result,
            witness=witness,
            ledger=ledger,
        )

    if operation == "validate_k6_bound":
        if "n" in payload:
            n_val = payload.get("n")
            if not _is_strict_int(n_val) or n_val != 6:
                return _reject(
                    query=query,
                    input_digest=in_digest,
                    domain={"kind": "k6_bound"},
                    error_code="INVALID_INPUT",
                    message=f"validate_k6_bound is fixed to n=6; conflicting n={n_val!r} rejected.",
                    draft_sha256=draft_sha256,
                    source_kind=source_kind,
                    claim_id=claim_id,
                    ledger=ledger,
                )
        min_count = payload.get("min_count")
        enumerate_all = payload.get("enumerate", False)
        if not _is_strict_int(min_count) or min_count not in (1, 2, 3):
            return _reject(
                query=query,
                input_digest=in_digest,
                domain={"kind": "k6_bound"},
                error_code="INVALID_INPUT",
                message="min_count must be strict integer 1, 2, or 3.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        if type(enumerate_all) is not bool:
            return _reject(
                query=query,
                input_digest=in_digest,
                domain={"kind": "k6_bound"},
                error_code="INVALID_INPUT",
                message="enumerate must be a boolean.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        if enumerate_all and "coloring" in payload and payload.get("coloring") is not None:
            return _reject(
                query=query,
                input_digest=in_digest,
                domain={"kind": "k6_bound"},
                error_code="INVALID_INPUT",
                message="enumerate=true and coloring are mutually exclusive for validate_k6_bound.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        if enumerate_all:
            try:
                res, witnesses = _enumerate_k6(min_count, deadline=deadline)
            except _BudgetTimeoutError as exc:
                return _reject(
                    query=query,
                    input_digest=in_digest,
                    domain={"kind": "k6_all_colorings", "n": 6, "colors": 2, "min_count": min_count},
                    error_code="OUT_OF_BUDGET",
                    message=str(exc),
                    draft_sha256=draft_sha256,
                    source_kind=source_kind,
                    claim_id=claim_id,
                    ledger=ledger,
                )
            res["applicability"] = "applicable"
            relation = "supports" if res["bound_holds"] else "refutes"
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={
                    "kind": "k6_all_colorings",
                    "n": 6,
                    "colors": 2,
                    "min_count": min_count,
                },
                execution_status="ok",
                coverage="exhaustive",
                relation=relation,
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                result=res,
                witness=witnesses,
                ledger=ledger,
            )

        coloring = payload.get("coloring")
        edge_colors, err = _parse_complete_coloring(6, coloring)
        if err is not None:
            return _reject(
                query=query,
                input_digest=in_digest,
                domain={"kind": "complete_graph_single_coloring", "n": 6},
                error_code="INVALID_INPUT",
                message=err,
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        mono_count = sum(
            1
            for a, b, c in combinations(range(6), 3)
            if edge_colors[(a, b)] == edge_colors[(a, c)] == edge_colors[(b, c)]
        )
        is_counterexample = mono_count < min_count
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "complete_graph_single_coloring", "n": 6, "min_count": min_count},
            execution_status="ok",
            coverage="decisive_witness" if is_counterexample else "partial",
            relation="refutes" if is_counterexample else "illustrates",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result={
                "checked_count": 1,
                "min_count_requested": min_count,
                "whole_graph_monochromatic_count": mono_count,
                "is_counterexample": is_counterexample,
                "applicability": "applicable",
            },
            witness=[{"monochromatic_triangles": mono_count}] if is_counterexample else [],
            ledger=ledger,
        )

    # --- 2. General finite simple undirected graph operations (Case D & variants) ---
    n = payload.get("n")
    edges_raw = payload.get("edges")
    adj, edges, err = _parse_simple_graph(n, edges_raw)
    if err is not None:
        code = "OUT_OF_BUDGET" if err.startswith("OUT_OF_BUDGET:") else "INVALID_INPUT"
        return _reject(
            query=query,
            input_digest=in_digest,
            domain={"kind": "single_graph"},
            error_code=code,
            message=err.removeprefix("OUT_OF_BUDGET:"),
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            ledger=ledger,
        )

    domain = {"kind": "single_graph", "vertices": n, "edges": len(edges)}
    comps = _components(n, adj)
    connected = len(comps) == 1

    # Validate optional delete_edge / delete_vertex arguments
    delete_edge = payload.get("delete_edge")
    norm_del_edge: tuple[int, int] | None = None
    if delete_edge is not None:
        if (
            not isinstance(delete_edge, list)
            or len(delete_edge) != 2
            or not all(_is_strict_int(x) for x in delete_edge)
        ):
            return _reject(
                query=query,
                input_digest=in_digest,
                domain=domain,
                error_code="INVALID_INPUT",
                message="delete_edge must be a [u, v] pair of strict integers.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        u, v = delete_edge
        cand = (u, v) if u < v else (v, u)
        if cand not in set(edges):
            return _reject(
                query=query,
                input_digest=in_digest,
                domain=domain,
                error_code="INVALID_INPUT",
                message=f"delete_edge {delete_edge} is not an edge of the graph.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        norm_del_edge = cand

    delete_vertex = payload.get("delete_vertex")
    if delete_vertex is not None:
        if not _is_strict_int(delete_vertex) or not (0 <= delete_vertex < n):
            return _reject(
                query=query,
                input_digest=in_digest,
                domain=domain,
                error_code="INVALID_INPUT",
                message=f"delete_vertex must be a strict integer in [0, {n - 1}].",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )

    def _finalize_simple(
        res_obj: dict[str, Any],
        props: dict[str, bool],
        default_relation: str,
        default_witness: list[Any],
    ) -> dict[str, Any]:
        res_obj["properties"] = props
        if target_claim is not None:
            rel, app_info, tc_err = _evaluate_target_claim(target_claim, props)
            if tc_err is not None:
                return _reject(
                    query=query,
                    input_digest=in_digest,
                    domain=domain,
                    error_code="INVALID_INPUT",
                    message=tc_err,
                    draft_sha256=draft_sha256,
                    source_kind=source_kind,
                    claim_id=claim_id,
                    ledger=ledger,
                )
            assert rel is not None and app_info is not None
            res_obj.update(app_info)
            final_rel = rel
            final_witness = default_witness if rel != "inapplicable" else []
        else:
            res_obj["applicability"] = "unassessed"
            final_rel = default_relation
            final_witness = default_witness

        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain=domain,
            execution_status="ok",
            coverage="decisive_witness",
            relation=final_rel,
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result=res_obj,
            witness=final_witness,
            ledger=ledger,
        )

    if operation == "is_connected":
        props = {"connected": connected}
        return _finalize_simple(
            {
                "checked_count": 1,
                "is_connected": connected,
                "component_count": len(comps),
                "components": comps[:MAX_WITNESSES],
            },
            props,
            "illustrates",
            [],
        )

    if operation == "triangle_cover":
        tc = _triangle_cover_stats(n, adj, edges)
        separates = tc["all_vertices_in_triangle"] != tc["all_edges_in_triangle"]
        props = {
            "connected": connected,
            "vertex_triangle_cover": tc["all_vertices_in_triangle"],
            "edge_triangle_cover": tc["all_edges_in_triangle"],
        }
        return _finalize_simple(
            {"checked_count": 1, **tc},
            props,
            "separates_conditions" if separates else "illustrates",
            tc["uncovered_edges"][:MAX_WITNESSES],
        )

    if operation == "bridges_and_edge_deletion":
        try:
            bridges = _find_bridges(n, adj, edges, deadline=deadline)
        except _BudgetTimeoutError as exc:
            return _reject(
                query=query,
                input_digest=in_digest,
                domain=domain,
                error_code="OUT_OF_BUDGET",
                message=str(exc),
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        res_b: dict[str, Any] = {
            "checked_count": 1,
            "is_connected": connected,
            "has_bridge": len(bridges) > 0,
            "bridges": bridges[:MAX_WITNESSES],
            "bridge_count": len(bridges),
        }
        if norm_del_edge is not None:
            after = _components(n, adj, ignore_edge=norm_del_edge)
            res_b["after_edge_deletion"] = {
                "deleted_edge": list(norm_del_edge),
                "is_connected": len(after) == 1,
                "component_count": len(after),
                "components": after[:MAX_WITNESSES],
            }
        props = {
            "connected": connected,
            "has_bridge": len(bridges) > 0,
            "bridgeless": len(bridges) == 0,
        }
        return _finalize_simple(res_b, props, "illustrates", bridges[:MAX_WITNESSES])

    if operation == "cut_vertices_and_vertex_deletion":
        try:
            cuts = _find_cut_vertices(n, adj, deadline=deadline)
        except _BudgetTimeoutError as exc:
            return _reject(
                query=query,
                input_digest=in_digest,
                domain=domain,
                error_code="OUT_OF_BUDGET",
                message=str(exc),
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                ledger=ledger,
            )
        res_c: dict[str, Any] = {
            "checked_count": 1,
            "is_connected": connected,
            "has_cut_vertex": len(cuts) > 0,
            "cut_vertices": cuts[:MAX_WITNESSES],
            "cut_vertex_count": len(cuts),
        }
        if delete_vertex is not None:
            after_v = _components(n, adj, ignore_vertex=delete_vertex)
            res_c["after_vertex_deletion"] = {
                "deleted_vertex": delete_vertex,
                "is_connected": len(after_v) == 1,
                "component_count": len(after_v),
                "components": after_v[:MAX_WITNESSES],
            }
        props = {
            "connected": connected,
            "has_cut_vertex": len(cuts) > 0,
            "cut_vertex_free": len(cuts) == 0,
        }
        return _finalize_simple(res_c, props, "illustrates", cuts[:MAX_WITNESSES])

    # Combined Case D operation: triangle_cover_and_bridges
    tc = _triangle_cover_stats(n, adj, edges)
    try:
        bridges = _find_bridges(n, adj, edges, deadline=deadline)
        cuts = _find_cut_vertices(n, adj, deadline=deadline)
    except _BudgetTimeoutError as exc:
        return _reject(
            query=query,
            input_digest=in_digest,
            domain=domain,
            error_code="OUT_OF_BUDGET",
            message=str(exc),
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            ledger=ledger,
        )
    res_d: dict[str, Any] = {
        "checked_count": 1,
        "is_connected": connected,
        "component_count": len(comps),
        "components": comps[:MAX_WITNESSES],
        **tc,
        "has_bridge": len(bridges) > 0,
        "bridges": bridges[:MAX_WITNESSES],
        "bridge_count": len(bridges),
        "has_cut_vertex": len(cuts) > 0,
        "cut_vertices": cuts[:MAX_WITNESSES],
    }
    if norm_del_edge is not None:
        after_e = _components(n, adj, ignore_edge=norm_del_edge)
        res_d["after_edge_deletion"] = {
            "deleted_edge": list(norm_del_edge),
            "is_connected": len(after_e) == 1,
            "component_count": len(after_e),
            "components": after_e[:MAX_WITNESSES],
        }
    if delete_vertex is not None:
        after_v = _components(n, adj, ignore_vertex=delete_vertex)
        res_d["after_vertex_deletion"] = {
            "deleted_vertex": delete_vertex,
            "is_connected": len(after_v) == 1,
            "component_count": len(after_v),
            "components": after_v[:MAX_WITNESSES],
        }

    props = {
        "connected": connected,
        "vertex_triangle_cover": tc["all_vertices_in_triangle"],
        "edge_triangle_cover": tc["all_edges_in_triangle"],
        "has_bridge": len(bridges) > 0,
        "bridgeless": len(bridges) == 0,
        "has_cut_vertex": len(cuts) > 0,
        "cut_vertex_free": len(cuts) == 0,
    }
    separates = tc["all_vertices_in_triangle"] != tc["all_edges_in_triangle"]
    default_rel = "separates_conditions" if separates else "illustrates"
    default_witness: list[Any] = (
        bridges[:MAX_WITNESSES]
        if bridges
        else (tc["uncovered_edges"][:MAX_WITNESSES] or tc["uncovered_vertices"][:MAX_WITNESSES])
    )
    return _finalize_simple(res_d, props, default_rel, default_witness)
