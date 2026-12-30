"""Run a small, paired experiment. The default transport is offline."""
import argparse
import hashlib
import http.client
import json
import os
import random
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import papers, review, skill_profiles
from .pilot import ARMS, CASES, HISTORY, ROOT, grade, messages


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")


def request(payload):
    conn = http.client.HTTPSConnection("api.deepseek.com", timeout=120)
    try:
        conn.request("POST", "/chat/completions", encode(payload), {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["DEEPSEEK_API_KEY"],
        })
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        data = json.loads(response.read())
        choice = data["choices"][0]
        # Retain the final answer and counters only.
        return {"content": choice["message"]["content"], "finish": choice["finish_reason"],
                "usage": data["usage"], "model": data["model"], "id": data.get("id")}
    finally:
        conn.close()


def plan(args):
    keys = list(CASES) if args.suite == "pilot" else [k for k in CASES if k.endswith("-1")]
    jobs = []
    rng = random.Random(args.seed)
    paper_suite = args.suite.startswith("papers-")
    if args.suite in ("review-dev", "skills-dev"):
        keys = list(review.BANK)
        rng.shuffle(keys)
    elif paper_suite:
        split = args.suite.removeprefix("papers-")
        keys = [k for k, item in papers.load().items() if item["split"] == split]
        rng.shuffle(keys)
    for rep in range(args.repeat):
        for key in keys:
            for arm in rng.sample(args.arms, len(args.arms)):
                if args.suite == "skills-dev":
                    prompt = skill_profiles.messages(review.BANK[key], arm)
                elif args.suite == "review-dev":
                    prompt = review.messages(review.BANK[key], arm)
                elif paper_suite:
                    prompt = papers.messages(papers.load()[key], arm)
                else:
                    prompt = messages(key, arm)
                payload = {"model": args.model, "thinking": {"type": args.thinking},
                           "response_format": {"type": "json_object"}, "max_tokens": args.max_tokens,
                           "messages": prompt}
                jobs.append({"case": key, "arm": arm, "repeat": rep, "payload": payload})
    return jobs


def summarize(rows, reference="baseline"):
    counts = {}
    paired = {}
    tokens = Counter()
    for row in rows:
        arm = row["arm"]
        counts.setdefault(arm, Counter())[row["status"]] += 1
        if row["status"] in {"pass", "wrong", "invalid", "truncated"}:
            paired.setdefault((row["case"], row["repeat"]), {})[arm] = row["status"] == "pass"
        tokens[arm] += row.get("usage", {}).get("total_tokens", 0)
    changes = {}
    for arm in sorted(counts.keys() - {reference}):
        pairs = [(p[reference], p[arm]) for p in paired.values() if arm in p and reference in p]
        if pairs:
            wins = sum(b and not a for a, b in pairs)
            losses = sum(a and not b for a, b in pairs)
            changes[arm] = {"paired": len(pairs), "recovered": wins, "regressed": losses,
                            "reference_pass": sum(a for a, _ in pairs), "gain": (wins-losses)/len(pairs)}
    return {"counts": counts, "tokens": tokens, "vs_" + reference: changes}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["smoke", "pilot", "papers-dev", "papers-holdout", "review-dev", "skills-dev"], default="smoke")
    parser.add_argument("--allow-holdout", action="store_true")
    parser.add_argument("--arms", nargs="+", choices=[*ARMS, *HISTORY, *skill_profiles.ARMS])
    parser.add_argument("--model", default="deepseek-flash")
    parser.add_argument("--thinking", choices=["enabled", "disabled"], default="enabled")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--truncated-from", action="append", type=Path,
                        help="Repeat in order for successive truncated development runs")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--out", type=Path, default=ROOT.parent / "proofforge-runs")
    args = parser.parse_args(argv)
    if args.suite == "skills-dev":
        args.arms = args.arms or list(skill_profiles.COMPARISON)
        if set(args.arms) - set(skill_profiles.COMPARISON):
            parser.error("Use only skill comparison arms with skills-dev.")
    else:
        args.arms = args.arms or list(ARMS)
        if set(args.arms) & set(skill_profiles.ARMS):
            parser.error("Skill comparison arms require skills-dev.")
    limit = 16384 if args.truncated_from else 8192
    if len(set(args.arms)) != len(args.arms) or not 1 <= args.repeat <= 20 or not 1 <= args.max_tokens <= limit:
        parser.error(f"Use distinct arms, 1..20 repeats and 1..{limit} output tokens.")
    if args.live and (not args.max_calls or args.max_calls < 1 or not os.getenv("DEEPSEEK_API_KEY")):
        parser.error("Live runs require DEEPSEEK_API_KEY and a positive --max-calls.")
    if args.suite == "papers-holdout" and args.live and not args.allow_holdout:
        parser.error("Live holdout requires --allow-holdout.")
    files = ["pilot.py", "runner.py"]
    if args.suite.startswith("papers-"):
        if set(args.arms) & HISTORY.keys():
            parser.error("Historical skill mappings are only defined for smoke and pilot.")
        files.extend(["papers.py", "paper_cases.json"])
    if args.suite in ("review-dev", "skills-dev"):
        if set(args.arms) & HISTORY.keys():
            parser.error("Historical skills are not mapped to proof audits.")
        files.extend(["review.py", "Review.lean"])
    if args.suite == "skills-dev":
        files.append("skill_profiles.py")
    jobs = plan(args)
    if args.truncated_from:
        from .calibration import ladder
        if args.suite != "papers-dev" or args.arms != ["baseline"] or args.repeat != 1:
            parser.error("Budget calibration requires papers-dev, baseline and one repeat.")
        config, previous = ladder(args.truncated_from)[-1]
        if args.max_tokens <= config["max_tokens"]:
            parser.error("Increase the output limit for calibration.")
        by_key = {job["case"]: job for job in jobs}
        jobs = [by_key[r["case"]] for r in previous if r["status"] == "truncated"]
        if not jobs:
            parser.error("No truncated cases.")
        for job in jobs:
            if dict(job["payload"], max_tokens=config["max_tokens"]) != dict(
                    config, messages=papers.messages(papers.load()[job["case"]], "baseline")):
                parser.error("Only the token budget may change.")
    source = hashlib.sha256(b"".join((Path(__file__).parent / f).read_bytes()
                                     for f in files)).hexdigest()
    manifest = {"live": args.live, "source": source, "seed": args.seed, "jobs": jobs}
    fingerprint = hashlib.sha256(encode(manifest)).hexdigest()[:16]
    folder = args.out / (("live-" if args.live else "mock-") + fingerprint)
    folder.mkdir(parents=True, exist_ok=True)
    print(f"{len(jobs)} planned, output {folder}")
    path = folder / "manifest.json"
    if not path.exists():
        revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        path.write_bytes(encode(dict(manifest, commit=revision.stdout.strip())))
    rows = []
    pending = []
    for idx, job in enumerate(jobs):
        path = folder / f"{idx:04}.json"
        if path.exists():
            rows.append(json.loads(path.read_bytes()))
        elif not args.live or len(pending) < args.max_calls:
            pending.append((idx, job, path))

    def execute(item):
        idx, job, path = item
        row = {k: v for k, v in job.items() if k != "payload"}
        start = time.monotonic()
        if args.live:
            try:
                row.update(request(job["payload"]))
            except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError, http.client.HTTPException) as exc:
                # A failed request may have been billed. Never retry implicitly.
                reason = str(exc) if type(exc) is RuntimeError and str(exc).startswith("HTTP ") else type(exc).__name__
                print(f"Stopped at job {idx}: {reason}. Check billing before resuming.")
                return None
            if row["finish"] != "stop":
                row["status"] = "truncated" if row["finish"] == "length" else "invalid"
            elif args.suite in ("review-dev", "skills-dev"):
                row["status"], row["parts"] = review.evaluate(review.BANK[row["case"]], row["content"])
            elif args.suite.startswith("papers-"):
                row["status"] = papers.grade(papers.load()[row["case"]], row["content"])
            else:
                row["status"] = grade(row["case"], row["content"])
        else:
            row["status"] = "mock"
        row["elapsed_s"] = round(time.monotonic() - start, 3)
        row["time_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        temp = path.with_suffix(".tmp")
        temp.write_bytes(encode(row))
        temp.replace(path)
        return row

    calls = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for start in range(0, len(pending), args.workers):
            batch = pending[start:start+args.workers]
            results = list(pool.map(execute, batch))
            if None in results:
                return 1
            rows.extend(results)
            if args.live:
                calls += len(batch)
                print(f"{len(rows)}/{len(jobs)} recorded", flush=True)
    summary = dict(summarize(rows), planned=len(jobs), recorded=len(rows), new_calls=calls)
    summary.update(summarize(rows, "adaptive"))
    if args.suite.startswith("papers-"):
        summary["contrast_pairs"] = papers.paired_scores(rows)
    if args.suite in ("review-dev", "skills-dev"):
        summary["audit"] = review.summarize(rows)
    if args.suite == "skills-dev":
        summary["vs_v2"] = summarize(rows, "v2")["vs_v2"]
    (folder / "summary.json").write_bytes(encode(summary))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
