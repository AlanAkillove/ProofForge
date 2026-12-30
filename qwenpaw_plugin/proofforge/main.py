# -*- coding: utf-8 -*-
"""ProofForge public-SDK QwenPaw plugin with workspace-scoped anti-forgery evidence ledger."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from typing import Any

from qwenpaw.plugins import PluginContext
from qwenpaw.plugins.tools import ToolContext, ToolResult, ToolSpec

# Entry modules run in the plugin's package namespace.
# pylint: disable-next=relative-beyond-top-level
from .core import (
    EvidenceLedger,
    eval_exact,
    finite_graph_check,
    index_proof,
    trace_step,
)

LEDGER_FILENAME = "evidence_ledger.json"


def _json_result(data: dict[str, Any], *, is_error: bool = False) -> ToolResult:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    return ToolResult.text(text, is_error=is_error) if is_error else ToolResult.text(text)


class Plugin:
    """ProofForge deterministic AI proof-reading plugin for QwenPaw."""

    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def _load_ledger(self, context: ToolContext) -> EvidenceLedger:
        raw = await context.storage.aread_json(LEDGER_FILENAME, {})
        ledger = EvidenceLedger()
        if isinstance(raw, dict):
            for rec in raw.values():
                if isinstance(rec, dict) and isinstance(rec.get("evidence_id"), str):
                    ledger.record(rec)
        return ledger

    async def _save_record(self, context: ToolContext, record: dict[str, Any]) -> None:
        raw = await context.storage.aread_json(LEDGER_FILENAME, {})
        if not isinstance(raw, dict):
            raw = {}
        ev_id = record.get("evidence_id")
        if isinstance(ev_id, str):
            raw[ev_id] = record
            await context.storage.awrite_json(LEDGER_FILENAME, raw)

    async def _run_and_record(
        self,
        context: ToolContext,
        fn: Any,
        arguments: dict[str, Any],
        tool_name: str,
    ) -> ToolResult:
        async with self._locks[context.workspace_id]:
            record = fn(arguments)
            await self._save_record(context, record)
        context.logger.info(
            "ProofForge tool completed",
            fields={
                "tool": tool_name,
                "execution_status": record.get("execution_status"),
                "error_code": record.get("error_code"),
                "evidence_id": record.get("evidence_id"),
            },
        )
        return _json_result(record)

    async def handle_index_proof(
        self,
        context: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        return await self._run_and_record(context, index_proof, arguments, "proofforge_index_proof")

    async def handle_check_graph(
        self,
        context: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        return await self._run_and_record(context, finite_graph_check, arguments, "proofforge_check_graph")

    async def handle_eval_exact(
        self,
        context: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        return await self._run_and_record(context, eval_exact, arguments, "proofforge_eval_exact")

    async def handle_trace_step(
        self,
        context: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        return await self._run_and_record(context, trace_step, arguments, "proofforge_trace_step")

    async def handle_verify_evidence(
        self,
        context: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        async with self._locks[context.workspace_id]:
            ledger = await self._load_ledger(context)
        res = ledger.verify(
            arguments["evidence_id"],
            expected_draft_sha256=arguments.get("expected_draft_sha256"),
            expected_input_digest=arguments.get("expected_input_digest"),
            expected_domain_kind=arguments.get("expected_domain_kind"),
            expected_claim_id=arguments.get("expected_claim_id"),
        )
        context.logger.info(
            "ProofForge evidence verification",
            fields={
                "evidence_id": arguments["evidence_id"],
                "valid": res.get("valid"),
                "error_code": res.get("error_code"),
            },
        )
        return _json_result(res)

    def register(self, context: PluginContext) -> None:
        context.register_tool(
            ToolSpec(
                name="proofforge_index_proof",
                description=(
                    "Anchor verbatim proof segments using Unicode codepoint offsets, compute raw UTF-8 "
                    "draft_sha256, classify source_kind trust (host_raw/user_file/model_copy/model_summary), "
                    "and record an auditable evidence_id in the workspace ledger."
                ),
                handler=self.handle_index_proof,
                input_schema={
                    "type": "object",
                    "properties": {
                        "schema_version": {"type": "string", "default": "1"},
                        "source_kind": {
                            "type": "string",
                            "enum": ["host_raw", "user_file", "model_copy", "model_summary"],
                        },
                        "text": {"type": "string"},
                        "expected_draft_sha256": {"type": "string"},
                        "segments": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "start": {"type": "integer"},
                                    "end": {"type": "integer"},
                                    "quote": {"type": "string"},
                                },
                                "required": ["id", "start", "end", "quote"],
                                "additionalProperties": False,
                            },
                        },
                    },
                    "required": ["source_kind", "text", "segments"],
                    "additionalProperties": False,
                },
                enabled=True,
            )
        )

        context.register_tool(
            ToolSpec(
                name="proofforge_check_graph",
                description=(
                    "Run deterministic finite_graph_check: (1) 2-colored complete graph local vertex vs "
                    "whole-graph monochromatic triangle counts and exact K6 32,768 enumeration; "
                    "(2) general simple undirected graph connectivity, vertex/edge triangle cover, "
                    "bridges/edge deletion, and cut vertices/vertex deletion."
                ),
                handler=self.handle_check_graph,
                input_schema={
                    "type": "object",
                    "properties": {
                        "schema_version": {"type": "string", "default": "1"},
                        "operation": {
                            "type": "string",
                            "enum": [
                                "count_monochromatic_triangles",
                                "validate_k6_bound",
                                "is_connected",
                                "triangle_cover",
                                "bridges_and_edge_deletion",
                                "cut_vertices_and_vertex_deletion",
                                "triangle_cover_and_bridges",
                            ],
                        },
                        "n": {"type": "integer"},
                        "vertex": {"type": "integer"},
                        "min_count": {"type": "integer"},
                        "enumerate": {"type": "boolean"},
                        "coloring": {"type": "array"},
                        "edges": {"type": "array"},
                        "delete_edge": {"type": "array"},
                        "delete_vertex": {"type": "integer"},
                        "draft_sha256": {"type": "string"},
                        "source_kind": {"type": "string"},
                        "claim_id": {"type": "string"},
                    },
                    "required": ["operation"],
                    "additionalProperties": False,
                },
                enabled=True,
            )
        )

        context.register_tool(
            ToolSpec(
                name="proofforge_eval_exact",
                description=(
                    "Evaluate a structured JSON integer/rational expression with exact Fraction arithmetic "
                    "and pre-execution budgets (<=64KiB, <=256 AST nodes, <=24 depth, <=4096-bit ints, "
                    "<=1024 exponent). Supports add/sub/mul/div/pow/floordiv/mod/gcd/divides/odd_part/"
                    "abs/eq/ne/lt/le/gt/ge and pairwise_not_divisible."
                ),
                handler=self.handle_eval_exact,
                input_schema={
                    "type": "object",
                    "properties": {
                        "schema_version": {"type": "string", "default": "1"},
                        "expr": {"type": "object"},
                        "draft_sha256": {"type": "string"},
                        "source_kind": {"type": "string"},
                        "claim_id": {"type": "string"},
                    },
                    "required": ["expr"],
                    "additionalProperties": False,
                },
                enabled=True,
            )
        )

        context.register_tool(
            ToolSpec(
                name="proofforge_trace_step",
                description=(
                    "Analyze a bipartite claim + route (AND/OR) proof dependency graph with independent "
                    "inference_status, cycle detection, failure propagation, reusable_claims identification, "
                    "and structural labels (unreferenced/alternative_available/affected/blocked/unknown)."
                ),
                handler=self.handle_trace_step,
                input_schema={
                    "type": "object",
                    "properties": {
                        "schema_version": {"type": "string", "default": "1"},
                        "target": {"type": "string"},
                        "claims": {"type": "array"},
                        "routes": {"type": "array"},
                        "draft_sha256": {"type": "string"},
                        "source_kind": {"type": "string"},
                    },
                    "required": ["target", "claims", "routes"],
                    "additionalProperties": False,
                },
                enabled=True,
            )
        )

        context.register_tool(
            ToolSpec(
                name="proofforge_verify_evidence",
                description=(
                    "Verify that an evidence_id exists in the workspace's anti-forgery evidence ledger "
                    "and still matches the current draft_sha256, input_digest, domain_kind, and claim_id."
                ),
                handler=self.handle_verify_evidence,
                input_schema={
                    "type": "object",
                    "properties": {
                        "evidence_id": {"type": "string"},
                        "expected_draft_sha256": {"type": "string"},
                        "expected_input_digest": {"type": "string"},
                        "expected_domain_kind": {"type": "string"},
                        "expected_claim_id": {"type": "string"},
                    },
                    "required": ["evidence_id"],
                    "additionalProperties": False,
                },
                enabled=True,
            )
        )


plugin = Plugin()
