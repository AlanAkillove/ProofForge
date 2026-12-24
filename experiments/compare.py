"""Check and summarize a single four-arm development run without API access."""
import argparse
import json
from collections import Counter
from pathlib import Path

from . import papers
from .pilot import ARMS


def read(folder):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    cases = {k: c for k, c in papers.load().items() if c["split"] == "dev"}
    expected = {(k, arm) for k in cases for arm in ARMS}
    jobs = manifest["jobs"]
    if not manifest["live"] or len(jobs) != len(expected) or {
            (j["case"], j["arm"]) for j in jobs} != expected:
        raise ValueError("Expected a complete four-arm development run")
    groups = {arm: {} for arm in ARMS}
    config = None
    for i, job in enumerate(jobs):
        key, arm = job["case"], job["arm"]
        payload = job["payload"].copy()
        if payload.pop("messages") != papers.messages(cases[key], arm):
            raise ValueError(f"Prompt mismatch at {i}")
        if config is not None and payload != config:
            raise ValueError("Mixed configurations")
        config = payload
        row = json.loads((folder / f"{i:04}.json").read_bytes())
        if (job["repeat"] != 0 or row["model"] != config["model"]
                or any(row[k] != job[k] for k in ("case", "arm", "repeat"))):
            raise ValueError(f"Job mismatch at {i}")
        status = "truncated" if row["finish"] == "length" else "invalid"
        if row["finish"] == "stop":
            status = papers.grade(cases[key], row["content"])
        if row["status"] != status:
            raise ValueError(f"Grade mismatch at {i}")
        groups[arm][key] = row
    return manifest, config, groups


def contrast(ref, other):
    gains, losses = [], []
    for key in sorted(ref):
        a, b = ref[key]["status"] == "pass", other[key]["status"] == "pass"
        if a != b:
            (gains if b else losses).append(key)
    return gains, losses


def report(folder):
    manifest, config, groups = read(folder)
    keys = sorted(groups["baseline"])
    lines = [
        "# 固定预算下的四组对照", "",
        f"运行提交 `{manifest['commit'][:7]}`，模型 `{config['model']}`，思考模式 "
        f"`{config['thinking']['type']}`，输出上限 {config['max_tokens']:,} token，种子 {manifest['seed']}。",
        "每个条件对每道开发题独立请求一次，不使用工具。所有组均重新采样，包括基线。"
        "只改变提示中的约束与流程要求，无法观测模型是否实际按步骤推理。", "",
        "| 条件 | 正确 | 答错 | 格式异常 | 截断 | 通过率 | 两题全对 | 输入 token | 输出 token | 总 token |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, group in groups.items():
        rows = list(group.values())
        c = Counter(r["status"] for r in rows)
        pairs = papers.paired_scores(rows)[arm]
        both = sum(s["both_pass"] for s in pairs.values())
        usage = [sum(r["usage"][k] for r in rows)
                 for k in ("prompt_tokens", "completion_tokens", "total_tokens")]
        lines.append(f"| {arm} | {c['pass']} | {c['wrong']} | {c['invalid']} | {c['truncated']} | "
                     f"{c['pass']/len(rows):.1%} | {both}/{len(rows)//2} | "
                     + " | ".join(f"{v:,}" for v in usage) + " |")
    lines.extend(["", "## 同题比较", "",
                  "首行是预先指定的主比较。新增指参考组未通过、比较组通过，退步方向相反。"
                  "未通过包括截断。每两题共享一个母题，同一题材只有三对，不能视为 36 次独立重复。", "",
                  "| 参考组 | 比较组 | 新增 | 退步 | 通过率差（百分点） |",
                  "|---|---|---:|---:|---:|"])
    for ref, arm in [("adaptive", "procedural"), ("baseline", "constraints"),
                     ("constraints", "adaptive"), ("baseline", "adaptive"), ("baseline", "procedural")]:
        gains, losses = contrast(groups[ref], groups[arm])
        lines.append(f"| {ref} | {arm} | {len(gains)} | {len(losses)} | "
                     f"{100*(len(gains)-len(losses))/len(keys):+.1f} |")
    lines += ["", "## 各题材通过数", "", "| 题材 | " + " | ".join(ARMS) + " |", "|---|" + "---:|"*4]
    for family in sorted({papers.load()[k]["family"] for k in keys}):
        subset = [k for k in keys if papers.load()[k]["family"] == family]
        counts = [sum(g[k]["status"] == "pass" for k in subset) for g in groups.values()]
        lines.append(f"| {family} | " + " | ".join(f"{n}/{len(subset)}" for n in counts) + " |")
    lines += ["", "## 逐题状态与输出 token", "", "| 题号 | " + " | ".join(ARMS) + " |", "|---|" + "---|"*4]
    for key in keys:
        lines.append(f"| {key} | " + " | ".join(
            f"{r['status']} {r['usage']['completion_tokens']}" for r in (g[key] for g in groups.values())) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(report(args.folder), encoding="utf8", newline="\n")
