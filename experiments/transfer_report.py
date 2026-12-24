"""Validate the exact requests and check returned answers locally."""
import argparse
import json
from pathlib import Path
from . import transfer as t
from .transfer_run import plan, select


def analyze(folder):
    totals = {"route":0, "baseline":0, "selected":0}
    results = []

    def read(name, arm, prompt):
        row = json.loads((folder/(name+".json")).read_bytes())
        if row["model"] != "deepseek-flash" or row["payload"] != {
                "model":"deepseek-flash", "messages":prompt, "max_tokens":4096,
                "thinking":{"type":"enabled"}, "response_format":{"type":"json_object"}}:
            raise ValueError("Mismatched job "+name)
        totals[arm] += row["usage"]["total_tokens"]
        return row

    for key, prompt in plan().items():
        route = read(key, "route", prompt)
        chosen = select(route)
        if key not in t.CASES:
            results.append((key,"none",chosen,"—","—"))
            continue
        case = t.CASES[key]
        scores = []
        for arm in ("baseline", "selected"):
            skill = chosen if arm=="selected" and chosen!="invalid" else "none"
            row = read(key+"-"+arm, arm, t.task_prompt(case,skill))
            scores.append(t.grade(key,row))
        results.append((key,case["skill"],chosen,*scores))
    return results, totals


def report(folder):
    rows, totals = analyze(folder)
    lines = ["# 五项技能的选择与交付测试", "",
             "模型 deepseek-flash，开启思考模式，输出上限 4,096 token。每个条件每题一次。",
             "从七项技能描述中选一项或放弃，随后在新会话中分别提交无指导题目和附选中技能正文的题目。"
             "两道普通任务只测试选择。", "",
             "| 目标技能 | 选对 | 无指导通过 | 选用后通过 |",
             "|---|---:|---:|---:|"]
    for name in sorted({r[1] for r in rows}):
        group = [r for r in rows if r[1]==name]
        scores = [sum(r[i]=="pass" for r in group) for i in (3,4)]
        values = [f"{v}/{len(group)}" if name!="none" else "—" for v in scores]
        lines.append(f"| {name} | {sum(r[2]==name for r in group)}/{len(group)} | " +
                     " | ".join(values)+" |")
    lines.extend(["", f"选择阶段 {totals['route']:,} token，无指导 {totals['baseline']:,}，"
                  f"选用后 {totals['selected']:,}，合计 {sum(totals.values()):,}。", "",
                  "| 题号 | 预期 | 实际 | 无指导 | 选用后 |", "|---|---|---|---|---|"])
    lines.extend("| "+" | ".join(row)+" |" for row in rows)
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(report(args.folder),encoding="utf8",newline="\n")
