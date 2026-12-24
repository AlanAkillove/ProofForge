"""Check and summarize a single four-arm development run without API access."""
import argparse
import json
from collections import Counter
from pathlib import Path

from . import papers, review, skill_profiles
from .pilot import ARMS


def read(folder, *, audit=False, skills=False):
    arms = skill_profiles.COMPARISON if skills else ARMS
    audit = audit or skills
    manifest = json.loads((folder / "manifest.json").read_bytes())
    cases = review.BANK if audit else {k: c for k, c in papers.load().items() if c["split"] == "dev"}
    messages = review.messages if audit else papers.messages
    if skills:
        messages = skill_profiles.messages
    expected = {(k, arm) for k in cases for arm in arms}
    jobs = manifest["jobs"]
    if not manifest["live"] or len(jobs) != len(expected) or {
            (j["case"], j["arm"]) for j in jobs} != expected:
        raise ValueError("Expected a complete development run with matching arms")
    groups = {arm: {} for arm in arms}
    config = None
    for i, job in enumerate(jobs):
        key, arm = job["case"], job["arm"]
        payload = job["payload"].copy()
        if payload.pop("messages") != messages(cases[key], arm):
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
            if audit:
                status, parts = review.evaluate(cases[key], row["content"])
                if parts != row["parts"]:
                    raise ValueError(f"Partial grade mismatch at {i}")
            else:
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


def skill_contrasts(groups):
    lines = ["## 同题比较", "",
             "以三个字段全部正确为准。新增和退步均以左列为参照。用量差包括输入和输出。", "",
             "| 参照 | 比较 | 新增 | 退步 | 净变化（百分点） | token 变化 |",
             "|---|---|---:|---:|---:|---:|"]
    for ref, target in [("v1", "v2"), ("baseline", "v2"), ("v2-core", "v2"),
                        ("v2-no-methods", "v2"), ("baseline", "v2-core")]:
        a, b = groups[ref], groups[target]
        gains, losses = contrast(a, b)
        delta = sum(b[k]["usage"]["total_tokens"] - a[k]["usage"]["total_tokens"] for k in a)
        lines.append(f"| {ref} | {target} | {len(gains)} | {len(losses)} | "
                     f"{100*(len(gains)-len(losses))/len(a):+.1f} | {delta:+,} |")
    lines += ["", "## 按材料拆分", "",
              "每格为全对数与题数。此处另列只算错原因标签的题数，便于区分归因分歧与定位错误。", "",
              "| 内容 | " + " | ".join(groups) + " |", "|---|" + "---:|"*len(groups)]
    for label, families in [("非形式化证明", {"lists", "matrix", "union"}),
                            ("Lean 语义", {"lean"}), ("版本证据", {"revision"})]:
        keys = [k for k, c in review.BANK.items() if c["family"] in families]
        scores = [sum(g[k]["status"] == "pass" for k in keys) for g in groups.values()]
        lines.append(f"| {label} | " + " | ".join(f"{n}/{len(keys)}" for n in scores) + " |")
    reason_only = [sum(r.get("parts") == {"first": True, "reason": False, "check": True}
                       for r in g.values()) for g in groups.values()]
    lines.append("| 仅原因标签不符（全题库） | " + " | ".join(map(str, reason_only)) + " |")
    return lines


def audit_report(folder, skills=False):
    manifest, config, groups = read(folder, audit=True, skills=skills)
    lines = [
        "# 证明审查的技能文本对照" if skills else "# 证明审查的四组对照", "",
        f"运行提交 `{manifest['commit'][:7]}`，模型 `{config['model']}`，思考模式 "
        f"`{config['thinking']['type']}`，输出上限 {config['max_tokens']:,} token，种子 {manifest['seed']}。",
        "每组独立审查同样的 12 对稿件。每份稿件只请求一次，不使用工具。",
        "按题材指定技能文本，未测试自动选择。" if skills else "四组只改变指导语，没有加载完整技能包。", "",
        "| 条件 | 全对 | 两稿均全对 | 答错 | 截断 | 格式异常 | 输入 token | 输出 token | 总 token |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    stats = review.summarize([r for group in groups.values() for r in group.values()])
    for arm, group in groups.items():
        c = Counter(r["status"] for r in group.values())
        u = [sum(r["usage"][k] for r in group.values())
             for k in ("prompt_tokens", "completion_tokens", "total_tokens")]
        s = stats[arm]
        lines.append(f"| {arm} | {c['pass']}/{len(group)} | {s['both_pass']}/{s['complete_pairs']} | "
                     f"{c['wrong']} | {c['truncated']} | {c['invalid']} | "
                     + " | ".join(f"{v:,}" for v in u) + " |")
    lines.extend(["", "## 分项表现", "",
                  "前三列分别检查首错位置、理由类别和独立核算。误收与误拒按首错位置是否为零判定，只计可解析的回答。", "",
                  "| 条件 | 位置 | 理由 | 核算 | 误收错误稿 | 误拒正确稿 |",
                  "|---|---:|---:|---:|---:|---:|"])
    for arm in groups:
        s = stats[arm]
        lines.append(f"| {arm} | {s['first']}/{s['total']} | {s['reason']}/{s['total']} | "
                     f"{s['check']}/{s['total']} | {s['accepted_flawed']}/{s['flawed']} | "
                     f"{s['rejected_valid']}/{s['valid']} |")
    if skills:
        lines.extend(["", *skill_contrasts(groups)])
    ref, target = ("v1", "v2") if skills else ("adaptive", "procedural")
    wins, losses = contrast(groups[ref], groups[target])
    lines.extend(["", "## 逐题核对", "",
                  f"{target} 相对 {ref} 新增 {len(wins)} 道全对，退步 {len(losses)} 道。"
                  "全对要求三个字段同时正确。下表仅列出不一致的字段或未交付的原因。", "",
                  "| 题号 | " + " | ".join(groups) + " |", "|---|" + "---|"*len(groups)])
    for key in sorted(review.BANK):
        cells = []
        for group in groups.values():
            r = group[key]
            cells.append(", ".join(k for k, ok in r.get("parts", {}).items() if not ok) or r["status"])
        lines.append(f"| {key} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--audit", action="store_true")
    mode.add_argument("--skills", action="store_true")
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    text = audit_report(args.folder, args.skills) if args.audit or args.skills else report(args.folder)
    args.output.write_text(text, encoding="utf8", newline="\n")
