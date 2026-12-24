"""Regrade a complete single-pass, baseline-only papers-dev run without API access."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median

from . import papers


def read_run(folder):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    if not manifest["live"]:
        raise ValueError("mock runs cannot measure accuracy")
    bank = papers.load()
    expected = {key for key, case in bank.items() if case["split"] == "dev"}
    jobs = manifest["jobs"]
    if len(jobs) != len(expected) or {j["case"] for j in jobs} != expected:
        raise ValueError("expected exactly one job per development case")
    rows = []
    config = None
    for i, job in enumerate(jobs):
        key = job["case"]
        case = bank[key]
        if job["arm"] != "baseline" or job["repeat"] != 0:
            raise ValueError("expected a single baseline run")
        payload = job["payload"].copy()
        if payload.pop("messages") != papers.messages(case, "baseline"):
            raise ValueError(f"{key}: prompt changed")
        if config is not None and payload != config:
            raise ValueError("mixed request settings")
        config = payload
        row = json.loads((folder / f"{i:04}.json").read_bytes())
        if any(row[k] != job[k] for k in ("case", "arm", "repeat")) or row["model"] != config["model"]:
            raise ValueError(f"{key}: result does not match job")
        status = {"length": "truncated"}.get(row["finish"], "invalid")
        if row["finish"] == "stop":
            status = papers.grade(case, row["content"])
        if row["status"] != status:
            raise ValueError(f"{key}: recorded grade differs from current grader")
        rows.append(row)
    return manifest["commit"], config, rows


def metrics(rows):
    status = Counter(r["status"] for r in rows)
    pairs = papers.paired_scores(rows).get("baseline", {})
    return [len(rows), status["pass"], status["wrong"], status["invalid"], status["truncated"],
            sum(p["both_pass"] for p in pairs.values()), sum(p["complete"] for p in pairs.values()),
            sum(r["usage"]["total_tokens"] for r in rows)]


def report(folder):
    commit, config, rows = read_run(folder)
    bank = papers.load()
    usage = Counter()
    for row in rows:
        for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
            usage[field] += row["usage"][field]
    lines = [
        "# 论文衍生题的无技能基线",
        "",
        f"提交 `{commit[:7]}`，模型 `{config['model']}`，思考模式 `{config['thinking']['type']}`，"
        f"单次输出上限 {config['max_tokens']} token。每道开发题计入一份响应，不使用工具。",
        "",
        "| 题材 | 题数 | 正确 | 答错 | 格式异常 | 截断 | 两题全对 | 总对数 | Token |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for family in sorted({bank[r["case"]]["family"] for r in rows}) + ["合计"]:
        group = [r for r in rows if family == "合计" or bank[r["case"]]["family"] == family]
        lines.append("| " + family + " | " + " | ".join(map(str, metrics(group))) + " |")
    lines.extend(["", f"输入 {usage['prompt_tokens']:,}，输出 {usage['completion_tokens']:,}，"
                  f"单次请求耗时中位数 {median(r['elapsed_s'] for r in rows):.2f} 秒。", "",
                  "## 交付结果与预算", ""])
    limited = [r for r in rows if r["status"] == "truncated"]
    empty = sum(not (r["content"] or "").strip() for r in limited)
    reasoning_only = sum(r["usage"].get("completion_tokens_details", {}).get("reasoning_tokens")
                         == config["max_tokens"] for r in limited)
    n, passed, _, _, _, both, pairs, _ = metrics(rows)
    for path in sorted(folder.glob("????.error.json")):
        event = json.loads(path.read_bytes())
        lines.extend([f"额外请求记录：`{event['case']}` 首次请求发生 {event['error']}，"
                      "重测后计入返回结果。用量和延迟统计不含首次失败的请求，其费用未知。", ""])
    lines.append(f"限额内答对 {passed}/{n}（{passed/n:.1%}），完整答对 {both}/{pairs} 对（{both/pairs:.1%}）。"
                 f"截断 {len(limited)} 次，其中 {empty} 次最终答案为空，{reasoning_only} 次推理 token 达到输出上限。")
    lines.extend(["", "截断、格式异常和答错均记为未通过。截断只能说明在指定预算下没有交付完整答案。"
                  "本轮不含技能组，无法判断技能增益。", "",
                  "| 目标 | 题数 | 正确 | 答错 | 格式异常 | 截断 |",
                  "|---|---:|---:|---:|---:|---:|"])

    def target(row):
        case = bank[row["case"]]
        if case["family"] == "permanent":
            return "计算"
        return "无解" if case["reference"] is None else "构造"

    for goal in ["构造", "无解", "计算"]:
        group = [r for r in rows if target(r) == goal]
        lines.append("| " + goal + " | " + " | ".join(map(str, metrics(group)[:5])) + " |")
    lines.extend(["", "## 逐题复核", "",
                  "| 题号 | 目标 | 结果 | 输出 token | 推理 token |",
                  "|---|---|---|---:|---:|"])
    for row in sorted(rows, key=lambda r: r["case"]):
        goal = target(row)
        u = row["usage"]
        reasoning = u.get("completion_tokens_details", {}).get("reasoning_tokens", "未知")
        lines.append(f"| {row['case']} | {goal} | {row['status']} | {u['completion_tokens']} | {reasoning} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(report(args.folder), encoding="utf-8", newline="\n")
