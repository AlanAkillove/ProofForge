"""Deterministic offline comparison. Run from any directory with Python 3.10+."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))
from review_revision import SCHEMA, compare, read, validate
from review_claim import review
sys.path.pop(0)
BASE = ROOT / "demo/revisions/base"


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def mutate(folder, case):
    dag = read(folder / "proof-dag.json")
    nodes = {r["id"]: r for r in dag["nodes"]}
    claim = read(folder / "claim.json")
    if case == "metadata":
        dag["created_by"]["model_or_tool"] = "changed"
    elif case in ("side", "multi"):
        nodes["S"]["statement"] += " (edited)"
        if case == "multi":
            nodes["L2"]["statement"] += " (edited)"
    elif case == "assumption":
        nodes["L1"]["assumptions"].append("All edges red.")
    elif case == "replace":
        (folder / "enumeration.txt").write_bytes(b"edited")
    elif case == "delete":
        (folder / "enumeration.txt").unlink()
    elif case in ("strengthen_true", "strengthen_false"):
        k = 2 if case == "strengthen_true" else 3
        claim = read(ROOT / f"demo/targets/k6-{k}.json")
        nodes["T0"]["statement"] = claim["statement"]
    elif case == "text":
        nodes["T0"]["statement"] += " (unconfirmed edit)"
    elif case == "drop_requirement":
        nodes["T0"]["verification"]["required"] = []
        claim["required"] = []
    elif case == "detach":
        nodes["T0"]["depends_on"].remove("C1")
    elif case != "unchanged":
        raise ValueError(case)
    if dag != read(folder / "proof-dag.json"):
        write(folder / "proof-dag.json", dag)
    if claim != read(folder / "claim.json"):
        write(folder / "claim.json", claim)
    return dag


def revision(folder, case, gold, expected):
    shutil.copytree(BASE, folder)
    dag = mutate(folder, case)
    schema = SCHEMA.is_valid(dag)
    graph = schema and validate(dag, set())["ok"]
    static, _ = compare(BASE, folder, False)
    result, code = compare(BASE, folder, True)
    actual = set(result["affected_nodes"])
    different = any(not (folder / p.name).exists() or
                    (folder / p.name).read_bytes() != p.read_bytes() for p in BASE.iterdir())
    full = {row["id"] for row in dag["nodes"]} if different else set()
    return dict(case=case, expected=expected, schema_ok=schema, graph_ok=graph,
                before_replay=static["revision_status"],
                status=result["revision_status"], affected=sorted(actual), path=result["impact_path"],
                full_extra=len(full-set(gold)), full_missed=len(set(gold)-full),
                extra=len(actual-set(gold)), missed=len(set(gold)-actual),
                ok=actual == set(gold) and result["revision_status"] == expected
                and code == ("PASS", "FAIL", "UNKNOWN").index(expected))


def threshold(folder, case, target_k, submission_k, expected):
    folder.mkdir()
    project = folder / "candidate"
    project.mkdir()
    doc = read(BASE / "claim.json")
    for path, k in [(folder / "target.json", target_k), (project / "claim.json", submission_k)]:
        item = deepcopy(doc)
        item["goal"]["min_count"] = k
        item["statement"] = item["statement"].replace("at least 1", f"at least {k}")
        write(path, item)
    result, code = review(project, folder / "target.json", "T0", True)
    status = ("PASS", "FAIL", "UNKNOWN")[code]
    return dict(case=case, expected=expected, status=status, match=result["target_match"],
                math=result["math_status"], ok=status == expected)


def run():
    with tempfile.TemporaryDirectory() as tmp:
        rows = [revision(Path(tmp)/case, case, gold, expected)
                for case, gold, expected in read(HERE / "revisions.json")]
        claims = [threshold(Path(tmp)/case, case, a, b, expected)
                  for case, a, b, expected in read(HERE / "claims.json")]
    summary = {key: sum(row[key] for row in rows)
               for key in ("full_extra", "full_missed", "extra", "missed")}
    for name, group in (("revision", rows), ("claim", claims)):
        for label, want in (("blocked", False), ("allowed", True)):
            subset = [r for r in group if (r["expected"] == "PASS") == want]
            summary[name + "_" + label] = dict(total=len(subset), errors=sum(
                (r["status"] == "PASS") != want for r in subset))
        summary[name + "_unknown"] = sum(r["status"] == "UNKNOWN" for r in group)
    summary["schema_pass"] = sum(r["schema_ok"] for r in rows)
    summary["graph_pass"] = sum(r["graph_ok"] for r in rows)
    summary["full_review_count"] = sum(len(r["affected"]) - r["extra"] + r["missed"]
                                       + r["full_extra"] - r["full_missed"] for r in rows)
    summary["targeted_review_count"] = sum(len(r["affected"]) for r in rows)
    summary["before_replay"] = {s: sum(r["before_replay"] == s for r in rows)
                                for s in ("PASS", "FAIL", "UNKNOWN")}
    return dict(summary=summary, revisions=rows, claims=claims,
                ok=all(r["ok"] for r in rows + claims)
                and summary["extra"] < summary["full_extra"]
                and summary["schema_pass"] == summary["graph_pass"] == len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run()
    if args.output:
        write(args.output, report)
    print(json.dumps(report["summary"], indent=2))
    sys.exit(0 if report["ok"] else 1)
