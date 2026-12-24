"""Regrade a complete single-pass, baseline-only papers-dev run without API access."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median

from . import papers


def read_run(folder, previous=None):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    if not manifest["live"]:
        raise ValueError("mock runs cannot measure accuracy")
    bank = papers.load()
    expected = {key for key, case in bank.items() if case["split"] == "dev"}
    if previous is not None:
        expected = {row["case"] for row in previous if row["status"] == "truncated"}
    jobs = manifest["jobs"]
    if not expected or len(jobs) != len(expected) or {j["case"] for j in jobs} != expected:
        raise ValueError("expected exactly one job per eligible development case")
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


def ladder(folders):
    """Validate that each follow-up contains precisely the previous length stops."""
    runs = []
    for folder in folders:
        _, config, rows = read_run(folder, runs[-1][1] if runs else None)
        if runs:
            prior = runs[-1][0]
            if config["max_tokens"] <= prior["max_tokens"] or dict(
                    config, max_tokens=prior["max_tokens"]) != prior:
                raise ValueError("only the output limit may increase")
        runs.append((config, rows))
    return runs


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


def budget_report(folders):
    runs = ladder(folders)
    first = runs[0][0]
    lines = [
        "# 开发题的输出预算校准",
        "",
        f"模型 `{first['model']}`，思考模式 `{first['thinking']['type']}`。"
        "每轮只对上一轮因长度限制而未完成的题发起新请求。各轮题目和提示相同，不传入此前的响应。",
        "",
        "| 输出上限 | 本轮题数 | 正确 | 答错 | 格式异常 | 截断 | 输入 token | 输出 token |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    latest = {}
    total = 0
    for config, rows in runs:
        latest.update((r["case"], r) for r in rows)
        total += sum(r["usage"]["total_tokens"] for r in rows)
        counts = [config["max_tokens"], *metrics(rows)[:5]]
        for field in ("prompt_tokens", "completion_tokens"):
            counts.append(sum(r["usage"][field] for r in rows))
        lines.append("| " + " | ".join(map(str, counts)) + " |")
    n, passed, _, _, _, both, pairs, _ = metrics(list(latest.values()))
    lines.extend(["", f"分轮重测后共答对 {passed}/{n}（{passed/n:.1%}），"
                  f"两题均答对 {both}/{pairs} 对（{both/pairs:.1%}）。"
                  f"含重复尝试的已返回用量合计 {total:,} token，不含未返回用量的网络超时。",
                  "", "这些是分轮策略的累计结果。后几轮只测了子集，无法估计全套题在统一高预算下的一次作答准确率。"
                  "重新采样也可能改变结果。本轮没有技能组，不能据此判断技能是否有效。",
                  "", "## 按题材查看最后一份响应", "",
                  "| 题材 | 题数 | 正确 | 答错 | 格式异常 | 截断 | 两题均正确 | 总对数 |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"])
    bank = papers.load()
    for family in sorted({bank[k]["family"] for k in latest}):
        group = [row for k, row in latest.items() if bank[k]["family"] == family]
        lines.append("| " + family + " | " + " | ".join(map(str, metrics(group)[:7])) + " |")
    lines.extend(["", "## 重测明细", "",
                  "| 题号 | 上限 | 状态 | 输出 token | 推理 token |",
                  "|---|---:|---|---:|---:|"])
    for config, rows in runs[1:]:
        for r in sorted(rows, key=lambda r: r["case"]):
            usage = r["usage"]
            thinking = usage.get("completion_tokens_details", {}).get("reasoning_tokens", "未知")
            lines.append(f"| {r['case']} | {config['max_tokens']} | {r['status']} | "
                         f"{usage['completion_tokens']} | {thinking} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--followup", type=Path, action="append")
    args = parser.parse_args()
    text = budget_report([args.folder, *args.followup]) if args.followup else report(args.folder)
    args.output.write_text(text, encoding="utf-8", newline="\n")
