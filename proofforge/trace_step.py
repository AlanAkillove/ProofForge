"""Bipartite claim + route (AND/OR) dependency and failure propagation checker."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from .contracts import (
    SCHEMA_VERSION,
    EvidenceLedger,
    build_evidence_record,
    canonical_digest,
    check_request_size,
)

CLAIM_STATUSES = frozenset({"assumed", "valid", "refuted", "unverified"})
INFERENCE_STATUSES = frozenset({"valid", "invalid", "unverified"})


def _reject(
    *,
    input_digest: str,
    error_code: str,
    message: str,
    draft_sha256: str | None,
    source_kind: str | None,
    claim_id: str | None,
    ledger: EvidenceLedger | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    res = {"checked_count": 0}
    if extra:
        res.update(extra)
    return build_evidence_record(
        query={"tool": "trace_step"},
        input_digest=input_digest,
        domain={"kind": "bipartite_proof_graph"},
        execution_status="rejected",
        error_code=error_code,
        message=message,
        draft_sha256=draft_sha256,
        source_kind=source_kind,
        claim_id=claim_id,
        result=res,
        ledger=ledger,
    )


def _evaluate_graph(
    claims: dict[str, dict[str, Any]],
    routes: dict[str, dict[str, Any]],
    topo_order: list[str],
    *,
    disabled_claim: str | None = None,
    disabled_route: str | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Evaluate claim and route statuses bottom-up along topological order."""
    routes_by_conc: dict[str, list[str]] = defaultdict(list)
    for rid, r in routes.items():
        if rid != disabled_route:
            routes_by_conc[r["conclusion"]].append(rid)

    claim_eval: dict[str, str] = {}
    route_eval: dict[str, str] = {}

    for cid in topo_order:
        c = claims[cid]
        base = c["status"]
        if cid == disabled_claim:
            claim_eval[cid] = "blocked"
            for rid in routes_by_conc[cid]:
                route_eval[rid] = "blocked"
            continue

        # Evaluate incoming routes first
        incoming = routes_by_conc[cid]
        for rid in incoming:
            r = routes[rid]
            inf = r["inference_status"]
            req_states = [claim_eval[req] for req in r["requires"]]
            if inf == "invalid" or any(s in ("refuted", "blocked") for s in req_states):
                route_eval[rid] = "blocked"
            elif inf == "valid" and all(s == "established" for s in req_states):
                route_eval[rid] = "effective"
            else:
                route_eval[rid] = "unknown"

        # Determine claim status
        if base == "refuted":
            claim_eval[cid] = "refuted"
        elif base in ("assumed", "valid"):
            claim_eval[cid] = "established"
        elif not incoming:
            claim_eval[cid] = "unknown"
        else:
            r_states = [route_eval[rid] for rid in incoming]
            if any(s == "effective" for s in r_states):
                claim_eval[cid] = "established"
            elif all(s == "blocked" for s in r_states):
                claim_eval[cid] = "blocked"
            else:
                claim_eval[cid] = "unknown"

    if disabled_route is not None:
        route_eval[disabled_route] = "blocked"
    return claim_eval, route_eval


def trace_step(
    payload: dict[str, Any],
    *,
    ledger: EvidenceLedger | None = None,
) -> dict[str, Any]:
    """Analyze a bipartite claim/route proof graph for cycles, reachability, and failure propagation."""
    size_err = check_request_size(payload)
    if size_err is not None:
        return _reject(
            input_digest="",
            error_code=size_err,
            message="Request exceeds 64 KiB budget or is not JSON-serializable.",
            draft_sha256=None,
            source_kind=None,
            claim_id=None,
            ledger=ledger,
        )

    if not isinstance(payload, dict):
        return _reject(
            input_digest=canonical_digest(payload),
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
    target = payload.get("target")

    if payload.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
        return _reject(
            input_digest=in_digest,
            error_code="UNSUPPORTED",
            message="Unsupported schema_version.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=target if isinstance(target, str) else None,
            ledger=ledger,
        )

    claims_raw = payload.get("claims")
    routes_raw = payload.get("routes")
    if not isinstance(claims_raw, list) or not isinstance(routes_raw, list) or not isinstance(target, str):
        return _reject(
            input_digest=in_digest,
            error_code="INVALID_INPUT",
            message="Payload requires 'target' (str), 'claims' (list), and 'routes' (list).",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=target if isinstance(target, str) else None,
            ledger=ledger,
        )

    claims: dict[str, dict[str, Any]] = {}
    for item in claims_raw:
        if not isinstance(item, dict):
            return _reject(
                input_digest=in_digest,
                error_code="INVALID_INPUT",
                message="Each claim must be an object.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=target,
                ledger=ledger,
            )
        cid = item.get("id")
        status = item.get("status", "unverified")
        if not isinstance(cid, str) or not cid.strip() or status not in CLAIM_STATUSES:
            return _reject(
                input_digest=in_digest,
                error_code="INVALID_INPUT",
                message=f"Invalid claim entry: {item!r}.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=target,
                ledger=ledger,
            )
        if cid in claims:
            return _reject(
                input_digest=in_digest,
                error_code="INVALID_INPUT",
                message=f"Duplicate claim id: {cid}.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=target,
                ledger=ledger,
            )
        claims[cid] = {
            "id": cid,
            "anchor": item.get("anchor"),
            "status": status,
        }

    if target not in claims:
        return _reject(
            input_digest=in_digest,
            error_code="INVALID_INPUT",
            message=f"Target claim {target!r} not found in claims.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=target,
            ledger=ledger,
        )

    routes: dict[str, dict[str, Any]] = {}
    for item in routes_raw:
        if not isinstance(item, dict):
            return _reject(
                input_digest=in_digest,
                error_code="INVALID_INPUT",
                message="Each route must be an object.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=target,
                ledger=ledger,
            )
        rid = item.get("id")
        conc = item.get("conclusion")
        reqs = item.get("requires")
        inf = item.get("inference_status", "unverified")
        if (
            not isinstance(rid, str)
            or not rid.strip()
            or not isinstance(conc, str)
            or conc not in claims
            or not isinstance(reqs, list)
            or not all(isinstance(r, str) and r in claims for r in reqs)
            or inf not in INFERENCE_STATUSES
        ):
            return _reject(
                input_digest=in_digest,
                error_code="INVALID_INPUT",
                message=f"Invalid route entry: {item!r}.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=target,
                ledger=ledger,
            )
        if rid in routes:
            return _reject(
                input_digest=in_digest,
                error_code="INVALID_INPUT",
                message=f"Duplicate route id: {rid}.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=target,
                ledger=ledger,
            )
        routes[rid] = {
            "id": rid,
            "conclusion": conc,
            "requires": list(reqs),
            "inference_status": inf,
        }

    # Build claim-level DAG (req -> conc) and check acyclicity via Kahn's algorithm
    dependents: dict[str, set[str]] = defaultdict(set)
    indeg: dict[str, int] = {cid: 0 for cid in claims}
    for r in routes.values():
        conc = r["conclusion"]
        for req in r["requires"]:
            if req == conc:
                return _reject(
                    input_digest=in_digest,
                    error_code="INVALID_INPUT",
                    message=f"Self-cyclic dependency in route {r['id']} on claim {conc}.",
                    draft_sha256=draft_sha256,
                    source_kind=source_kind,
                    claim_id=target,
                    ledger=ledger,
                )
            if conc not in dependents[req]:
                dependents[req].add(conc)
                indeg[conc] += 1

    queue = deque(sorted(cid for cid, d in indeg.items() if d == 0))
    topo_order: list[str] = []
    while queue:
        curr = queue.popleft()
        topo_order.append(curr)
        for nxt in sorted(dependents[curr]):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)

    if len(topo_order) != len(claims):
        cycle_nodes = sorted(cid for cid in claims if cid not in set(topo_order))
        return _reject(
            input_digest=in_digest,
            error_code="INVALID_INPUT",
            message=f"Cycle detected involving claims: {cycle_nodes}.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=target,
            ledger=ledger,
            extra={"cycle_claims": cycle_nodes},
        )

    # Evaluate baseline statuses
    claim_eval, route_eval = _evaluate_graph(claims, routes, topo_order)

    # Backward reachability from target
    routes_by_conc: dict[str, list[str]] = defaultdict(list)
    for rid, r in routes.items():
        routes_by_conc[r["conclusion"]].append(rid)

    reachable_claims: set[str] = {target}
    reachable_routes: set[str] = set()
    stack = [target]
    while stack:
        cid = stack.pop()
        for rid in routes_by_conc[cid]:
            if rid not in reachable_routes:
                reachable_routes.add(rid)
                for req in routes[rid]["requires"]:
                    if req not in reachable_claims:
                        reachable_claims.add(req)
                        stack.append(req)

    unreferenced_claims = sorted(cid for cid in claims if cid not in reachable_claims)
    unreferenced_routes = sorted(rid for rid in routes if rid not in reachable_routes)

    # Failure propagation: downstream of refuted claims or invalid routes
    # Note: independent valid/assumed claims are NOT contaminated.
    affected_routes: set[str] = set()
    affected_claims: set[str] = set()
    for rid, r in routes.items():
        if r["inference_status"] == "invalid" or any(
            claims[req]["status"] == "refuted" or req in affected_claims for req in r["requires"]
        ):
            affected_routes.add(rid)
            conc = r["conclusion"]
            if claims[conc]["status"] not in ("valid", "assumed"):
                affected_claims.add(conc)
    # Propagate transitively in topological order
    for cid in topo_order:
        for rid in routes_by_conc[cid]:
            r = routes[rid]
            if rid in affected_routes or any(
                claims[req]["status"] == "refuted" or req in affected_claims for req in r["requires"]
            ):
                affected_routes.add(rid)
                if claims[cid]["status"] not in ("valid", "assumed"):
                    affected_claims.add(cid)

    # Alternative availability: if target is currently established, which reachable claims/routes
    # can be removed while leaving target still established?
    alternative_claims: list[str] = []
    alternative_routes: list[str] = []
    if claim_eval[target] == "established":
        for cid in sorted(reachable_claims):
            if cid == target:
                continue
            ce_alt, _ = _evaluate_graph(claims, routes, topo_order, disabled_claim=cid)
            if ce_alt[target] == "established":
                alternative_claims.append(cid)
        for rid in sorted(reachable_routes):
            ce_alt, _ = _evaluate_graph(claims, routes, topo_order, disabled_route=rid)
            if ce_alt[target] == "established":
                alternative_routes.append(rid)

    # Independent surviving claims: valid/assumed claims that remain uncontaminated
    reusable_claims = sorted(
        cid
        for cid, c in claims.items()
        if c["status"] in ("valid", "assumed") and cid not in affected_claims
    )

    target_status = claim_eval[target]
    claim_labels: dict[str, list[str]] = {}
    for cid in sorted(claims):
        labels: list[str] = []
        if cid in unreferenced_claims:
            labels.append("unreferenced")
        if cid in alternative_claims:
            labels.append("alternative_available")
        if cid in affected_claims:
            labels.append("affected")
        if claim_eval[cid] == "blocked":
            labels.append("blocked")
        elif claim_eval[cid] == "unknown":
            labels.append("unknown")
        claim_labels[cid] = labels

    route_labels: dict[str, list[str]] = {}
    for rid in sorted(routes):
        labels = []
        if rid in unreferenced_routes:
            labels.append("unreferenced")
        if rid in alternative_routes:
            labels.append("alternative_available")
        if rid in affected_routes:
            labels.append("affected")
        if route_eval[rid] == "blocked":
            labels.append("blocked")
        elif route_eval[rid] == "unknown":
            labels.append("unknown")
        route_labels[rid] = labels

    return build_evidence_record(
        query={"tool": "trace_step"},
        input_digest=in_digest,
        domain={
            "kind": "bipartite_proof_graph",
            "target": target,
            "claim_count": len(claims),
            "route_count": len(routes),
        },
        execution_status="ok",
        coverage="exhaustive",
        relation="supports" if target_status == "established" else "illustrates",
        draft_sha256=draft_sha256,
        source_kind=source_kind,
        claim_id=target,
        result={
            "checked_count": len(claims) + len(routes),
            "target": target,
            "target_proof_status": target_status,
            "target_truth_note": (
                "Structural route status reflects only the declared proof routes; "
                "a blocked route does not by itself prove the target statement is mathematically false."
            ),
            "claim_status": claim_eval,
            "route_status": route_eval,
            "claim_labels": claim_labels,
            "route_labels": route_labels,
            "reusable_claims": reusable_claims,
            "unreferenced_claims": unreferenced_claims,
            "unreferenced_routes": unreferenced_routes,
            "alternative_available_claims": alternative_claims,
            "alternative_available_routes": alternative_routes,
            "affected_claims": sorted(affected_claims),
            "affected_routes": sorted(affected_routes),
        },
        ledger=ledger,
    )
