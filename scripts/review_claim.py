"""Review a bounded K6 claim against an independently supplied target."""
import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

from witness import validate_witness


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def read(path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("input too large")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def count_k6(k):
    edges = list(combinations(range(6), 2))
    triangles = [sum(1 << edges.index(e) for e in combinations(t, 2))
                 for t in combinations(range(6), 3)]
    hist = [0] * 21
    witness = None
    for mask in range(1 << len(edges)):
        count = sum((mask & t) in (0, t) for t in triangles)
        hist[count] += 1
        if count < k and witness is None:
            witness = [{"edge": list(e), "color": (mask >> i) & 1} for i, e in enumerate(edges)]
    return {i: n for i, n in enumerate(hist) if n}, witness


def local(root, name):
    require(isinstance(name, str) and name and ":" not in name and
            not Path(name).anchor and "\\" not in name and ".." not in Path(name).parts,
            "INVALID_PATH")
    path = (root / name).resolve()
    require(path.is_relative_to(root) and path.is_file(), "MISSING_OR_EXTERNAL_FILE")
    return path


def review(root, target, node, recompute):
    target = target.resolve()
    require(not target.is_relative_to(root), "TARGET_INSIDE_PROJECT")
    if not target.is_file():
        return dict(scope="claim", target_match="UNCONFIRMED", coverage="UNASSESSED",
                    math_status="UNKNOWN", release_status="UNKNOWN", release_eligible=False,
                    findings=["MISSING_TARGET"], next_action="REVIEW_TARGET"), 2
    expected = read(target)
    candidate = read(local(root, "claim.json"))
    return review_loaded(root, expected, candidate, node, recompute)


def review_loaded(root, expected, candidate, node, recompute):
    fields = {"project_id", "artifact_id", "node_id", "statement", "assumptions",
              "definitions", "required", "goal"}
    fixed = {"kind": "monochromatic_triangles_lower_bound", "graph": "complete",
             "colors": 2, "quantifier": "forall_edge_colorings", "n": 6}
    for item in (candidate, expected):
        require(isinstance(item, dict) and fields <= item.keys() and
                item.keys() <= fields | {"evidence"}, "INVALID_CLAIM")
        for key in ("project_id", "artifact_id", "node_id", "statement"):
            require(isinstance(item[key], str) and item[key].strip(), "INVALID_ID_OR_TEXT")
        for key in ("assumptions", "definitions", "required"):
            require(isinstance(item[key], list) and all(isinstance(v, str) for v in item[key]),
                    "INVALID_CONTEXT")
        goal = item["goal"]
        require(isinstance(goal, dict) and goal.keys() == fixed.keys() | {"min_count"},
                "INVALID_GOAL")
        for key in ("n", "colors", "min_count"):
            require(type(goal[key]) is int and goal[key] > 0, "INVALID_PARAMETER")
        require(all(type(goal[key]) is str for key in ("kind", "graph", "quantifier")),
                "INVALID_PARAMETER")
        require(item["node_id"] == node, "NODE_MISMATCH")
    goal = candidate["goal"]
    diff = [k for k in sorted(fields - {"goal"}) if candidate[k] != expected[k]]
    diff += ["goal." + k for k in sorted(goal) if goal[k] != expected["goal"][k]]
    text_only = {"statement", "definitions", "assumptions"}
    match = "MISMATCH" if set(diff) - text_only else "UNCONFIRMED" if diff else "MATCH"
    report = dict(scope="claim", node_id=node, target_match=match,
                  diff=diff, coverage="UNASSESSED", math_status="UNKNOWN",
                  release_status="FAIL" if match == "MISMATCH" else "UNKNOWN",
                  release_eligible=False, next_action="REVIEW_TARGET", findings=[])
    evidence = candidate.get("evidence")
    if "evidence" in expected:
        require(evidence == expected["evidence"], "EVIDENCE_BINDING_MISMATCH")
    if "evidence" in candidate:
        require(isinstance(evidence, dict) and set(evidence) == {"path", "sha256"},
                "INVALID_EVIDENCE")
        path = local(root, evidence["path"])
        require(path.stat().st_size <= 1_000_000, "EVIDENCE_TOO_LARGE")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != evidence["sha256"]:
            report.update(coverage="STALE", release_status="FAIL",
                          findings=["EVIDENCE_CHANGED"], next_action="REVIEW_EVIDENCE")
            return report, 1
        report["findings"].append("DIGEST_MATCH_ONLY")
    k = goal["min_count"]
    if any(goal[key] != v for key, v in fixed.items()) or k not in (1, 2, 3):
        report["findings"].append("UNSUPPORTED_GOAL")
        return report, 1 if match == "MISMATCH" else 2
    if (expected.get("evidence") and expected["goal"] == dict(fixed, min_count=1)
            and k > 1):
        report["coverage"] = "INSUFFICIENT"
    if match != "MATCH":
        report["findings"].append("TARGET_CHANGED")
        return report, 1 if match == "MISMATCH" else 2
    if not recompute:
        report.update(next_action="RECOMPUTE")
        return report, 2
    histogram, witness = count_k6(k)
    failures = sum(n for m, n in histogram.items() if m < k)
    report["computation"] = dict(method="k6-triangle-count-v1", goal=goal,
                                 checked=sum(histogram.values()), histogram=histogram,
                                 minimum=min(histogram), below_threshold=failures)
    if not failures and sum(histogram.values()) != 32768:
        report.update(coverage="INSUFFICIENT", next_action="RECOMPUTE")
        report["findings"].append("INCOMPLETE_ENUMERATION")
        return report, 2
    if failures:
        report["candidate_witness"] = witness
        if not validate_witness(6, k, witness):
            report.update(witness_status="FAIL", next_action="CHECK_WITNESS")
            report["findings"].append("INVALID_CANDIDATE_WITNESS")
            return report, 2
        report.update(witness_status="PASS", coverage="SUFFICIENT", math_status="FAIL",
                      release_status="FAIL", next_action="REVISE_CLAIM")
        report["findings"].append("VERIFIED_COUNTEREXAMPLE")
        return report, 1
    report.update(coverage="SUFFICIENT", math_status="PASS", next_action="HUMAN_REVIEW")
    return report, 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--node", required=True)
    parser.add_argument("--recompute", action="store_true")
    args = parser.parse_args()
    try:
        result, code = review(args.project.resolve(), args.target.resolve(),
                              args.node, args.recompute)
    except (ValueError, OSError, RecursionError) as error:
        reason = str(error) if type(error) is ValueError else "INPUT_ERROR"
        result = dict(scope="claim", findings=[reason], math_status="UNKNOWN",
                      release_status="FAIL", release_eligible=False)
        code = 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
