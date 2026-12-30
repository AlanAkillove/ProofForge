"""Unified contracts, error codes, budgets, and session evidence ledger."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

SCHEMA_VERSION = "1"
ENGINE_VERSION = "0.2.0-dev"

MAX_REQUEST_BYTES = 64 * 1024  # 64 KiB
MAX_WITNESSES = 10

ERROR_CODES = frozenset(
    {
        "INVALID_INPUT",
        "ANCHOR_MISMATCH",
        "STALE_DRAFT",
        "SCOPE_MISMATCH",
        "UNSUPPORTED",
        "OUT_OF_BUDGET",
        "UNDEFINED",
        "TOOL_UNAVAILABLE",
        "INCONCLUSIVE",
    }
)

SOURCE_KINDS = frozenset(
    {
        "host_raw",
        "user_file",
        "model_copy",
        "model_summary",
    }
)

RELATIONS = frozenset(
    {
        "supports",
        "refutes",
        "illustrates",
        "separates_conditions",
        "unassigned",
    }
)

EXECUTION_STATUSES = frozenset({"ok", "rejected", "error"})
COVERAGE_KINDS = frozenset({"exhaustive", "decisive_witness", "partial", "none"})


def utf8_sha256(text: str) -> str:
    """Compute SHA-256 over the exact raw UTF-8 byte sequence."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    """Serialize JSON canonically for deterministic input digests."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def canonical_digest(obj: Any) -> str:
    """Compute SHA-256 over canonical JSON representation."""
    return hashlib.sha256(canonical_json_bytes(obj)).hexdigest()


def check_request_size(payload: Any, max_bytes: int = MAX_REQUEST_BYTES) -> str | None:
    """Return OUT_OF_BUDGET if serialized payload exceeds max_bytes."""
    try:
        size = len(canonical_json_bytes(payload))
    except (TypeError, ValueError):
        return "INVALID_INPUT"
    if size > max_bytes:
        return "OUT_OF_BUDGET"
    return None


def make_evidence_id() -> str:
    """Generate a unique evidence identifier."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"ev_{stamp}_{uuid4().hex[:12]}"


def build_evidence_record(
    *,
    query: dict[str, Any],
    input_digest: str,
    domain: dict[str, Any],
    execution_status: str,
    result: dict[str, Any],
    coverage: str = "none",
    relation: str = "unassigned",
    witness: list[Any] | None = None,
    error_code: str | None = None,
    message: str | None = None,
    draft_sha256: str | None = None,
    source_kind: str | None = None,
    claim_id: str | None = None,
    ledger: "EvidenceLedger | None" = None,
) -> dict[str, Any]:
    """Build a contract-compliant evidence record and optionally persist it."""
    if execution_status not in EXECUTION_STATUSES:
        raise ValueError(f"Unknown execution_status: {execution_status}")
    if coverage not in COVERAGE_KINDS:
        raise ValueError(f"Unknown coverage: {coverage}")
    if relation not in RELATIONS:
        raise ValueError(f"Unknown relation: {relation}")
    if error_code is not None and error_code not in ERROR_CODES:
        raise ValueError(f"Unknown error_code: {error_code}")

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "evidence_id": make_evidence_id(),
        "engine_version": ENGINE_VERSION,
        "draft_sha256": draft_sha256,
        "source_kind": source_kind,
        "claim_id": claim_id,
        "query": query,
        "input_digest": input_digest,
        "domain": domain,
        "relation": relation,
        "execution_status": execution_status,
        "error_code": error_code,
        "coverage": coverage,
        "checked_count": result.get("checked_count", 0) if isinstance(result, dict) else 0,
        "result": result,
        "witness": list(witness[:MAX_WITNESSES]) if witness else [],
    }
    if message:
        record["message"] = message
    if ledger is not None:
        ledger.record(record)
    return record


class EvidenceLedger:
    """Session ledger for verifying genuine tool evidence and detecting staleness."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path is not None else None
        self._records: dict[str, dict[str, Any]] = {}
        if self._path is not None and self._path.is_file():
            for line in self._path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                item = json.loads(line)
                ev_id = item.get("evidence_id")
                if isinstance(ev_id, str):
                    self._records[ev_id] = item

    def record(self, evidence: dict[str, Any]) -> None:
        ev_id = evidence["evidence_id"]
        self._records[ev_id] = evidence
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(evidence, ensure_ascii=False, sort_keys=True) + "\n")

    def get(self, evidence_id: str) -> dict[str, Any] | None:
        return self._records.get(evidence_id)

    def verify(
        self,
        evidence_id: str,
        *,
        expected_draft_sha256: str | None = None,
        expected_input_digest: str | None = None,
        expected_domain_kind: str | None = None,
        expected_claim_id: str | None = None,
    ) -> dict[str, Any]:
        """Verify that an evidence_id exists in the ledger and matches current draft/input/scope."""
        rec = self.get(evidence_id)
        if rec is None:
            return {
                "valid": False,
                "error_code": "INVALID_INPUT",
                "reason": "EVIDENCE_NOT_FOUND_IN_LEDGER",
                "evidence_id": evidence_id,
            }
        if expected_draft_sha256 is not None and rec.get("draft_sha256") != expected_draft_sha256:
            return {
                "valid": False,
                "error_code": "STALE_DRAFT",
                "reason": "DRAFT_DIGEST_MISMATCH",
                "evidence_id": evidence_id,
                "recorded_draft_sha256": rec.get("draft_sha256"),
                "expected_draft_sha256": expected_draft_sha256,
            }
        if expected_input_digest is not None and rec.get("input_digest") != expected_input_digest:
            return {
                "valid": False,
                "error_code": "STALE_DRAFT",
                "reason": "INPUT_DIGEST_MISMATCH",
                "evidence_id": evidence_id,
                "recorded_input_digest": rec.get("input_digest"),
                "expected_input_digest": expected_input_digest,
            }
        if expected_domain_kind is not None:
            actual_kind = (rec.get("domain") or {}).get("kind")
            if actual_kind != expected_domain_kind:
                return {
                    "valid": False,
                    "error_code": "SCOPE_MISMATCH",
                    "reason": "DOMAIN_KIND_MISMATCH",
                    "evidence_id": evidence_id,
                    "recorded_domain_kind": actual_kind,
                    "expected_domain_kind": expected_domain_kind,
                }
        if expected_claim_id is not None and rec.get("claim_id") != expected_claim_id:
            return {
                "valid": False,
                "error_code": "SCOPE_MISMATCH",
                "reason": "CLAIM_ID_MISMATCH",
                "evidence_id": evidence_id,
                "recorded_claim_id": rec.get("claim_id"),
                "expected_claim_id": expected_claim_id,
            }
        return {
            "valid": True,
            "error_code": None,
            "evidence_id": evidence_id,
            "record": rec,
        }
