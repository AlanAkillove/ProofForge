"""Structured JSON exact integer/rational evaluator with pre-execution budget guards."""

from __future__ import annotations

import math
import time
from fractions import Fraction
from typing import Any

from .contracts import (
    MAX_WITNESSES,
    SCHEMA_VERSION,
    EvidenceLedger,
    build_evidence_record,
    canonical_digest,
    check_request_size,
)

MAX_EXPR_NODES = 256
MAX_EXPR_DEPTH = 24
MAX_INT_BITS = 4096
MAX_EXPONENT = 1024
MAX_SET_ITEMS = 256
MAX_WALL_SECONDS = 2.0

_ALLOWED_EVAL_KEYS = frozenset(
    {
        "schema_version",
        "expr",
        "draft_sha256",
        "source_kind",
        "claim_id",
        "target_claim",
        "timeout_seconds",
    }
)

ARITH_BINARY_OPS = frozenset({"add", "sub", "mul", "div", "floordiv", "mod", "gcd"})
COMPARE_OPS = frozenset({"eq", "ne", "lt", "le", "gt", "ge", "divides"})
UNARY_OPS = frozenset({"abs", "odd_part"})
ALL_OPS = ARITH_BINARY_OPS | COMPARE_OPS | UNARY_OPS | {"pow", "pairwise_not_divisible"}


class _EvalError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _is_strict_int(val: Any) -> bool:
    return type(val) is int


def _check_fraction_bits(val: Fraction) -> None:
    if val.numerator.bit_length() > MAX_INT_BITS or val.denominator.bit_length() > MAX_INT_BITS:
        raise _EvalError("OUT_OF_BUDGET", f"Intermediate value exceeds {MAX_INT_BITS}-bit limit.")


def _require_int_fraction(val: Fraction, context: str) -> int:
    if val.denominator != 1:
        raise _EvalError("INVALID_INPUT", f"{context} requires integer operands.")
    return val.numerator


def _odd_part(n: int) -> int:
    if n <= 0:
        raise _EvalError("UNDEFINED", "odd_part is defined only for positive integers.")
    while (n & 1) == 0:
        n >>= 1
    return n


def _format_value(val: Fraction | bool) -> dict[str, Any]:
    if type(val) is bool:
        return {"type": "bool", "value": val}
    assert isinstance(val, Fraction)
    if val.denominator == 1:
        return {"type": "int", "value": str(val.numerator)}
    return {
        "type": "rat",
        "numerator": str(val.numerator),
        "denominator": str(val.denominator),
        "exact": f"{val.numerator}/{val.denominator}",
    }


class _Evaluator:
    def __init__(self, *, deadline: float | None = None) -> None:
        self.nodes = 0
        self.deadline = deadline

    def _check_deadline(self) -> None:
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise _EvalError("OUT_OF_BUDGET", "Wall-clock time budget exceeded.")

    def eval_node(self, node: Any, depth: int = 1) -> Fraction | bool:
        self._check_deadline()
        self.nodes += 1
        if self.nodes > MAX_EXPR_NODES:
            raise _EvalError("OUT_OF_BUDGET", f"Expression exceeds {MAX_EXPR_NODES} AST nodes.")
        if depth > MAX_EXPR_DEPTH:
            raise _EvalError("OUT_OF_BUDGET", f"Expression exceeds depth {MAX_EXPR_DEPTH}.")
        if not isinstance(node, dict):
            raise _EvalError("INVALID_INPUT", "Expression node must be a JSON object.")

        # Literals
        if "int" in node and len(node) == 1:
            raw = node["int"]
            if not _is_strict_int(raw):
                raise _EvalError("INVALID_INPUT", "int literal must be a strict integer.")
            if raw.bit_length() > MAX_INT_BITS:
                raise _EvalError("OUT_OF_BUDGET", f"int literal exceeds {MAX_INT_BITS}-bit limit.")
            return Fraction(raw, 1)

        if "rat" in node and len(node) == 1:
            raw = node["rat"]
            if not isinstance(raw, list) or len(raw) != 2:
                raise _EvalError("INVALID_INPUT", "rat literal must be [numerator, denominator].")
            num, den = raw[0], raw[1]
            if not (_is_strict_int(num) and _is_strict_int(den)):
                raise _EvalError("INVALID_INPUT", "rat numerator and denominator must be strict integers.")
            if den == 0:
                raise _EvalError("UNDEFINED", "Rational denominator cannot be zero.")
            if num.bit_length() > MAX_INT_BITS or den.bit_length() > MAX_INT_BITS:
                raise _EvalError("OUT_OF_BUDGET", f"rat literal exceeds {MAX_INT_BITS}-bit limit.")
            val = Fraction(num, den)
            _check_fraction_bits(val)
            return val

        op = node.get("op")
        if not isinstance(op, str) or op not in ALL_OPS:
            raise _EvalError("UNSUPPORTED", f"Unsupported expression op: {op!r}.")

        if op in UNARY_OPS:
            if "arg" not in node:
                raise _EvalError("INVALID_INPUT", f"Unary op {op} requires 'arg'.")
            arg = self.eval_node(node["arg"], depth + 1)
            if type(arg) is bool:
                raise _EvalError("INVALID_INPUT", f"Unary op {op} requires numeric arg.")
            assert isinstance(arg, Fraction)
            if op == "abs":
                return abs(arg)
            n = _require_int_fraction(arg, "odd_part")
            return Fraction(_odd_part(n), 1)

        if op == "pow":
            if "base" not in node or "exp" not in node:
                raise _EvalError("INVALID_INPUT", "pow requires 'base' and 'exp'.")
            base = self.eval_node(node["base"], depth + 1)
            if type(base) is bool:
                raise _EvalError("INVALID_INPUT", "pow base must be numeric.")
            assert isinstance(base, Fraction)

            raw_exp = node["exp"]
            if _is_strict_int(raw_exp):
                exp = raw_exp
            elif isinstance(raw_exp, dict):
                ev_exp = self.eval_node(raw_exp, depth + 1)
                if type(ev_exp) is bool:
                    raise _EvalError("INVALID_INPUT", "pow exp must be an integer.")
                exp = _require_int_fraction(ev_exp, "pow exp")
            else:
                raise _EvalError("INVALID_INPUT", "pow exp must be a strict integer or integer expr.")

            if exp < 0:
                raise _EvalError("UNSUPPORTED", "Negative exponents are not supported in v1.")
            if exp > MAX_EXPONENT:
                raise _EvalError("OUT_OF_BUDGET", f"Exponent {exp} exceeds limit {MAX_EXPONENT}.")
            if base == 0 and exp == 0:
                raise _EvalError("UNDEFINED", "0^0 is undefined.")

            # Pre-execution bit-width growth check
            abs_num = abs(base.numerator)
            abs_den = abs(base.denominator)
            if abs_num > 1 and (abs_num.bit_length() - 1) * exp >= MAX_INT_BITS:
                raise _EvalError("OUT_OF_BUDGET", f"pow numerator would exceed {MAX_INT_BITS} bits.")
            if abs_den > 1 and (abs_den.bit_length() - 1) * exp >= MAX_INT_BITS:
                raise _EvalError("OUT_OF_BUDGET", f"pow denominator would exceed {MAX_INT_BITS} bits.")

            res = base ** exp
            _check_fraction_bits(res)
            return res

        if op == "pairwise_not_divisible":
            items = node.get("values")
            if not isinstance(items, list) or len(items) < 2:
                raise _EvalError("INVALID_INPUT", "pairwise_not_divisible requires a list of >= 2 integers.")
            if len(items) > MAX_SET_ITEMS:
                raise _EvalError("OUT_OF_BUDGET", f"values length exceeds {MAX_SET_ITEMS}.")
            nums: list[int] = []
            for raw in items:
                if not _is_strict_int(raw) or raw <= 0:
                    raise _EvalError("INVALID_INPUT", "pairwise_not_divisible requires positive strict integers.")
                if raw.bit_length() > MAX_INT_BITS:
                    raise _EvalError("OUT_OF_BUDGET", f"Integer exceeds {MAX_INT_BITS} bits.")
                nums.append(raw)
            if len(set(nums)) != len(nums):
                raise _EvalError("INVALID_INPUT", "pairwise_not_divisible requires distinct integers.")
            ordered = sorted(nums)
            for i in range(len(ordered)):
                for j in range(i + 1, len(ordered)):
                    if ordered[j] % ordered[i] == 0:
                        return False
            return True

        # Binary arithmetic & comparison ops
        if "lhs" not in node or "rhs" not in node:
            raise _EvalError("INVALID_INPUT", f"Binary op {op} requires 'lhs' and 'rhs'.")
        lhs = self.eval_node(node["lhs"], depth + 1)
        rhs = self.eval_node(node["rhs"], depth + 1)
        if type(lhs) is bool or type(rhs) is bool:
            raise _EvalError("INVALID_INPUT", f"Binary op {op} requires numeric operands.")
        assert isinstance(lhs, Fraction) and isinstance(rhs, Fraction)

        if op == "add":
            if lhs.denominator.bit_length() + rhs.denominator.bit_length() > MAX_INT_BITS:
                raise _EvalError("OUT_OF_BUDGET", "add denominator product exceeds bit budget.")
            res = lhs + rhs
            _check_fraction_bits(res)
            return res
        if op == "sub":
            if lhs.denominator.bit_length() + rhs.denominator.bit_length() > MAX_INT_BITS:
                raise _EvalError("OUT_OF_BUDGET", "sub denominator product exceeds bit budget.")
            res = lhs - rhs
            _check_fraction_bits(res)
            return res
        if op == "mul":
            if (
                lhs.numerator.bit_length() + rhs.numerator.bit_length() > MAX_INT_BITS
                or lhs.denominator.bit_length() + rhs.denominator.bit_length() > MAX_INT_BITS
            ):
                raise _EvalError("OUT_OF_BUDGET", "mul intermediate exceeds bit budget.")
            res = lhs * rhs
            _check_fraction_bits(res)
            return res
        if op == "div":
            if rhs == 0:
                raise _EvalError("UNDEFINED", "Division by zero.")
            if (
                lhs.numerator.bit_length() + rhs.denominator.bit_length() > MAX_INT_BITS
                or lhs.denominator.bit_length() + rhs.numerator.bit_length() > MAX_INT_BITS
            ):
                raise _EvalError("OUT_OF_BUDGET", "div intermediate exceeds bit budget.")
            res = lhs / rhs
            _check_fraction_bits(res)
            return res
        if op in ("floordiv", "mod", "gcd", "divides"):
            a = _require_int_fraction(lhs, op)
            b = _require_int_fraction(rhs, op)
            if op == "floordiv":
                if b == 0:
                    raise _EvalError("UNDEFINED", "Floor division by zero.")
                return Fraction(a // b, 1)
            if op == "mod":
                if b == 0:
                    raise _EvalError("UNDEFINED", "Modulo by zero.")
                return Fraction(a % b, 1)
            if op == "gcd":
                return Fraction(math.gcd(a, b), 1)
            # divides: a | b
            if a == 0:
                return b == 0
            return (b % a) == 0

        if op == "eq":
            return lhs == rhs
        if op == "ne":
            return lhs != rhs
        if op == "lt":
            return lhs < rhs
        if op == "le":
            return lhs <= rhs
        if op == "gt":
            return lhs > rhs
        if op == "ge":
            return lhs >= rhs
        raise _EvalError("UNSUPPORTED", f"Unsupported op: {op!r}.")


def eval_exact(
    payload: dict[str, Any],
    *,
    ledger: EvidenceLedger | None = None,
) -> dict[str, Any]:
    """Evaluate a structured JSON integer/rational expression with pre-execution budget guards."""
    query = {"tool": "check_example", "primitive": "eval_exact"}
    size_err = check_request_size(payload)
    if size_err is not None:
        return build_evidence_record(
            query=query,
            input_digest="",
            domain={"kind": "exact_expression"},
            execution_status="rejected",
            error_code=size_err,
            message="Request exceeds 64 KiB budget or is not JSON-serializable.",
            result={"checked_count": 0},
            ledger=ledger,
        )

    if not isinstance(payload, dict):
        return build_evidence_record(
            query=query,
            input_digest=canonical_digest(payload),
            domain={"kind": "exact_expression"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message="Payload must be a JSON object.",
            result={"checked_count": 0},
            ledger=ledger,
        )

    in_digest = canonical_digest(payload)
    draft_sha256 = payload.get("draft_sha256")
    source_kind = payload.get("source_kind")
    claim_id = payload.get("claim_id")

    unknown_keys = sorted(set(payload.keys()) - _ALLOWED_EVAL_KEYS)
    if unknown_keys:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "exact_expression"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message=f"Unsupported keys for eval_exact: {unknown_keys}.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result={"checked_count": 0},
            ledger=ledger,
        )

    if payload.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "exact_expression"},
            execution_status="rejected",
            error_code="UNSUPPORTED",
            message="Unsupported schema_version.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result={"checked_count": 0},
            ledger=ledger,
        )

    raw_timeout = payload.get("timeout_seconds")
    if raw_timeout is None:
        deadline = time.monotonic() + MAX_WALL_SECONDS
    elif isinstance(raw_timeout, bool) or not isinstance(raw_timeout, (int, float)) or raw_timeout <= 0 or raw_timeout > MAX_WALL_SECONDS:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "exact_expression"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message=f"timeout_seconds must be a positive number <= {MAX_WALL_SECONDS}.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result={"checked_count": 0},
            ledger=ledger,
        )
    else:
        deadline = time.monotonic() + float(raw_timeout)

    target_claim = payload.get("target_claim")
    if target_claim is not None:
        if (
            not isinstance(target_claim, dict)
            or sorted(set(target_claim.keys()) - {"expected_bool"}) != []
            or type(target_claim.get("expected_bool")) is not bool
        ):
            return build_evidence_record(
                query=query,
                input_digest=in_digest,
                domain={"kind": "exact_expression"},
                execution_status="rejected",
                error_code="INVALID_INPUT",
                message="target_claim must be {'expected_bool': true|false}.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                result={"checked_count": 0},
                ledger=ledger,
            )

    expr = payload.get("expr")
    if not isinstance(expr, dict):
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "exact_expression"},
            execution_status="rejected",
            error_code="INVALID_INPUT",
            message="Payload requires an 'expr' JSON object.",
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result={"checked_count": 0},
            ledger=ledger,
        )

    evaluator = _Evaluator(deadline=deadline)
    try:
        value = evaluator.eval_node(expr)
    except _EvalError as exc:
        return build_evidence_record(
            query=query,
            input_digest=in_digest,
            domain={"kind": "exact_expression", "nodes_evaluated": evaluator.nodes},
            execution_status="rejected",
            error_code=exc.code,
            message=exc.message,
            draft_sha256=draft_sha256,
            source_kind=source_kind,
            claim_id=claim_id,
            result={"checked_count": 0, "nodes_evaluated": evaluator.nodes},
            ledger=ledger,
        )

    # Also capture lhs/rhs exact values for top-level comparisons (useful for Case C)
    details: dict[str, Any] = {
        "checked_count": 1,
        "nodes_evaluated": evaluator.nodes,
        "output": _format_value(value),
    }
    witness: list[Any] = []
    if expr.get("op") in COMPARE_OPS and "lhs" in expr and "rhs" in expr:
        sub_eval = _Evaluator(deadline=deadline)
        lhs_val = sub_eval.eval_node(expr["lhs"])
        rhs_val = sub_eval.eval_node(expr["rhs"])
        details["lhs"] = _format_value(lhs_val)
        details["rhs"] = _format_value(rhs_val)
        witness = [{"lhs": details["lhs"], "op": expr["op"], "rhs": details["rhs"], "result": value}]
    elif expr.get("op") == "pairwise_not_divisible":
        ordered = sorted(expr["values"])
        pairs = [
            [ordered[i], ordered[j]]
            for i in range(len(ordered))
            for j in range(i + 1, len(ordered))
            if ordered[j] % ordered[i] == 0
        ]
        details["divisible_pairs"] = pairs[:MAX_WITNESSES]
        details["divisible_pair_count"] = len(pairs)
        witness = pairs[:MAX_WITNESSES]

    if target_claim is not None:
        if type(value) is not bool:
            return build_evidence_record(
                query={**query, "op": expr.get("op", "literal")},
                input_digest=in_digest,
                domain={"kind": "exact_expression", "nodes_evaluated": evaluator.nodes},
                execution_status="rejected",
                error_code="INVALID_INPUT",
                message="target_claim.expected_bool requires a boolean-valued expression.",
                draft_sha256=draft_sha256,
                source_kind=source_kind,
                claim_id=claim_id,
                result={"checked_count": 0, "nodes_evaluated": evaluator.nodes},
                ledger=ledger,
            )
        relation = "supports" if value is target_claim["expected_bool"] else "refutes"
        details["applicability"] = "applicable"
        details["target_claim"] = target_claim
    else:
        relation = "illustrates"
        details["applicability"] = "unassessed"

    return build_evidence_record(
        query={**query, "op": expr.get("op", "literal")},
        input_digest=in_digest,
        domain={"kind": "exact_expression", "nodes_evaluated": evaluator.nodes},
        execution_status="ok",
        coverage="decisive_witness",
        relation=relation,
        draft_sha256=draft_sha256,
        source_kind=source_kind,
        claim_id=claim_id,
        result=details,
        witness=witness,
        ledger=ledger,
    )
