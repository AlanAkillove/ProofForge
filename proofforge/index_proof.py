"""Verbatim proof indexing with raw UTF-8 hashing and Unicode codepoint anchors."""

from __future__ import annotations

from typing import Any

from .contracts import (
    SCHEMA_VERSION,
    SOURCE_KINDS,
    EvidenceLedger,
    build_evidence_record,
    canonical_digest,
    check_request_size,
    utf8_sha256,
)

SOURCE_TRUST = {
    "host_raw": {
        "independently_confirmed": True,
        "may_represent_original_draft": True,
        "note": "Original text passed directly by host.",
    },
    "user_file": {
        "independently_confirmed": True,
        "may_represent_original_draft": True,
        "note": "Original text loaded directly from user file.",
    },
    "model_copy": {
        "independently_confirmed": False,
        "may_represent_original_draft": True,
        "note": "Copied by model from conversation; internal consistency only.",
    },
    "model_summary": {
        "independently_confirmed": False,
        "may_represent_original_draft": False,
        "note": "Explanatory summary only; must not be treated as the user's original draft.",
    },
}


def index_proof(
    payload: dict[str, Any],
    *,
    ledger: EvidenceLedger | None = None,
) -> dict[str, Any]:
    """Validate verbatim segment anchors and compute draft_sha256 over raw UTF-8 bytes."""
    query = {"tool": "index_proof"}
    size_err = check_request_size(payload)
    if size_err is not None:
        return build_evidence_record(
            query=query,
            input_digest="",
            domain={"kind": "proof_draft"},
            execution_status="rejected",
            error_code=size_err,
            message="Request payload exceeds budget or is not JSON-serializable.",
            result={"checked_count": 0},
            ledger=ledger,
        )

    if not isinstance(payload, dict):
        return build_evidence_record(
            query=query,
            input_digest=canonical_digest(payload),
            domain={"kind": "proof_draft"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message="Payload must be a JSON object.",
            result={"checked_count": 0},
            ledger=ledger,
        )

    in_digest = canonical_digest(payload)
    if payload.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "proof_draft"},
            execution_status="rejected",
            error_code="UNSUPPORTED",
            message="Unsupported schema_version.",
            result={"checked_count": 0},
            ledger=ledger,
        )

    source_kind = payload.get("source_kind")
    if not isinstance(source_kind, str) or source_kind not in SOURCE_KINDS:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "proof_draft"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message=f"source_kind must be one of {sorted(SOURCE_KINDS)}.",
            result={"checked_count": 0},
            ledger=ledger,
        )

    text = payload.get("text")
    if not isinstance(text, str) or not text:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "proof_draft"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message="text must be a non-empty string.",
            source_kind=source_kind,
            result={"checked_count": 0},
            ledger=ledger,
        )

    segments = payload.get("segments")
    if not isinstance(segments, list):
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "proof_draft"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message="segments must be a list.",
            source_kind=source_kind,
            result={"checked_count": 0},
            ledger=ledger,
        )

    draft_sha256 = utf8_sha256(text)
    expected_prev = payload.get("expected_draft_sha256")
    if expected_prev is not None and expected_prev != draft_sha256:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "proof_draft", "codepoints": len(text)},
            execution_status="rejected",
            error_code="STALE_DRAFT",
            message="Draft text changed; previous draft_sha256 no longer matches.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            result={
                "checked_count": 0,
                "expected_draft_sha256": expected_prev,
                "actual_draft_sha256": draft_sha256,
            },
            ledger=ledger,
        )

    seen_ids: set[str] = set()
    anchored: list[dict[str, Any]] = []
    text_len = len(text)

    for idx, seg in enumerate(segments):
        if not isinstance(seg, dict):
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={"kind": "proof_draft", "codepoints": text_len},
                execution_status="rejected",
                error_code="INVALID_INPUT",
                message=f"Segment at index {idx} must be an object.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                result={"checked_count": idx},
                ledger=ledger,
            )
        seg_id = seg.get("id")
        start = seg.get("start")
        end = seg.get("end")
        quote = seg.get("quote")
        if (
            not isinstance(seg_id, str)
            or not seg_id.strip()
            or type(start) is not int
            or type(end) is not int
            or not isinstance(quote, str)
            or not quote
        ):
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={"kind": "proof_draft", "codepoints": text_len},
                execution_status="rejected",
                error_code="INVALID_INPUT",
                message=f"Segment at index {idx} has invalid id, start, end, or quote.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                result={"checked_count": idx},
                ledger=ledger,
            )
        if seg_id in seen_ids:
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={"kind": "proof_draft", "codepoints": text_len},
                execution_status="rejected",
                error_code="ANCHOR_MISMATCH",
                message=f"Duplicate segment id: {seg_id}.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                result={"checked_count": idx, "duplicate_id": seg_id},
                ledger=ledger,
            )
        if not (0 <= start < end <= text_len):
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={"kind": "proof_draft", "codepoints": text_len},
                execution_status="rejected",
                error_code="ANCHOR_MISMATCH",
                message=f"Segment {seg_id} offset [{start}, {end}) out of bounds [0, {text_len}).",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                result={"checked_count": idx, "segment_id": seg_id},
                ledger=ledger,
            )
        actual_slice = text[start:end]
        if actual_slice != quote:
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={"kind": "proof_draft", "codepoints": text_len},
                execution_status="rejected",
                error_code="ANCHOR_MISMATCH",
                message=f"Segment {seg_id} quote does not match text[{start}:{end}] verbatim.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                result={
                    "checked_count": idx,
                    "segment_id": seg_id,
                    "expected_quote": quote,
                    "actual_slice": actual_slice,
                },
                ledger=ledger,
            )
        seen_ids.add(seg_id)
        anchored.append(
            {
                "id": seg_id,
                "start": start,
                "end": end,
                "quote": actual_slice,
                "quote_sha256": utf8_sha256(actual_slice),
            }
        )

    trust = SOURCE_TRUST[source_kind]
    return build_evidence_record(
        query=query,
        input_digest=in_digest,
        domain={"kind": "proof_draft", "codepoints": text_len, "utf8_bytes": len(text.encode("utf-8"))},
        execution_status="ok",
        coverage="exhaustive",
        relation="illustrates",
        draft_sha256=draft_sha256,
        source_kind=source_kind,
        result={
            "checked_count": len(anchored),
            "draft_sha256": draft_sha256,
            "source_trust": trust,
            "anchors": anchored,
        },
        ledger=ledger,
    )
