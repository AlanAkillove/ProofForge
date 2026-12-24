"""Run or replay the bounded Theta pilot. No network unless --live is set."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
from threading import Lock
import time

from . import theta as t
from .runner import encode, request

SETTINGS = dict(model="deepseek-flash", thinking={"type":"enabled"},
                response_format={"type":"json_object"}, max_tokens=4096)
TURNS = 5


def prompt(task, arm, files):
    return [
        dict(role="system", content=t.guidance(task, arm) + """
Benchmark rules take priority over skill output instructions. Reply with one JSON object.
Choose one action per turn. Read one or several virtual excerpts with {"read":["name",...]}.
Use task-specific tools if useful. Submit {"final":ANSWER} where ANSWER matches the given
schema. No external files or commands. You have five turns including submission."""),
        dict(role="user", content=t.QUESTIONS[task] + "\nFiles: " + ", ".join(files)),
    ]


def tool(task, files, action, lean):
    if not isinstance(action, dict) or len(action) != 1:
        return "invalid action"
    key, args = next(iter(action.items()))
    if key == "read" and isinstance(args, list) and 0 < len(args) <= len(files):
        if all(isinstance(k, str) and k in files for k in args):
            return {k:files[k] for k in args}
    if task == "search" and key == "gap" and isinstance(args, list) and len(args) == 2:
        a,b = args
        if type(a) is type(b) is int and 1 <= a <= b <= min(40,a+9):
            return {str(i):t.gap(i) for i in range(a,b+1)}
    if task == "repair" and key == "check":
        return t.check(files, args, lean)
    return "invalid action"


def episode(task, arm, files, lean, fetch):
    messages = prompt(task, arm, files)
    tokens = 0
    for turn in range(1,TURNS+1):
        row = fetch(dict(SETTINGS, messages=messages))
        if row is None:
            return "pending", turn-1, tokens
        tokens += row["usage"]["total_tokens"]
        if row["finish"] != "stop":
            return row["finish"], turn, tokens
        try:
            action = json.loads(row["content"])
        except (TypeError, ValueError, RecursionError):
            action = None
        if isinstance(action, dict) and set(action) == {"final"}:
            ok = t.grade(task, files, action["final"], lean)
            return "pass" if ok else "wrong", turn, tokens
        if turn < TURNS:
            result = tool(task, files, action, lean)
            messages.append(dict(role="assistant", content=row["content"] or "{}"))
            messages.append(dict(role="user", content=json.dumps(result, ensure_ascii=False)
                                 + f"\nRemaining turns including submission: {TURNS-turn}"))
    return "exhausted", TURNS, tokens


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=t.ROOT.parent/"proofforge-runs"/"theta")
    parser.add_argument("--lean", default="lean")
    parser.add_argument("--csv", type=Path, help="Write episode scores, without raw responses")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--replay", action="store_true", help="Regrade published pilot actions")
    parser.add_argument("--max-calls", type=int, default=0)
    args = parser.parse_args()
    if args.live and (args.max_calls < 1 or not os.getenv("DEEPSEEK_API_KEY")):
        parser.error("Supply a positive call cap and DEEPSEEK_API_KEY")
    files = t.fixtures(args.source)
    lean = shutil.which(args.lean)
    if not lean:
        parser.error("Provide Lean 4.31.0 via PATH or --lean")
    lean = str(Path(lean).resolve())
    version = subprocess.check_output([lean,"--version"], text=True).strip()
    if "version 4.31.0," not in version or t.check(files["repair"],["unfold defectOf","omega"],lean) != "ok":
        parser.error("Lean 4.31.0 reference proof failed preflight")
    print(version, t.REV, flush=True)
    lock = Lock()
    calls = 0
    trace = {}
    if args.replay:
        for line in Path(__file__).with_name("theta-actions.jsonl").read_bytes().splitlines():
            item = json.loads(line)
            trace[item["task"], item["arm"], item["turn"]] = dict(
                content=json.dumps(item["action"]), finish=item["finish"],
                usage={"total_tokens":item["tokens"]})

    def run(pair):
        task, arm = pair
        replies = []

        def fetch(payload):
            nonlocal calls
            if args.replay:
                return trace[task, arm, len(replies)+1]
            digest = hashlib.sha256(encode([t.REV, version, files[task], payload])).hexdigest()
            path = args.out/task/arm/(digest+".json")
            if path.exists():
                return json.loads(path.read_bytes())
            with lock:
                if not args.live or calls >= args.max_calls:
                    return None
                calls += 1
            start = time.monotonic()
            row = request(payload)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(encode(dict(row, payload=payload, elapsed=round(time.monotonic()-start,3))))
            tmp.replace(path)
            return row
        def record(payload):
            row = fetch(payload)
            if row:
                replies.append(row["content"])
            return row

        status, turns, tokens = episode(task, arm, files[task], lean, record)
        # Keep strict scores. Diagnose a bare, verifiable answer separately.
        bare = False
        if status == "exhausted":
            try:
                bare = t.grade(task, files[task], json.loads(replies[-1]), lean)
            except (TypeError, ValueError, RecursionError):
                pass
        print(task, arm, status, turns, tokens, flush=True)
        return task, arm, status, turns, tokens, bare

    jobs = [(task, arm) for task in files for arm in t.ARMS]
    random.Random(42).shuffle(jobs)
    with ThreadPoolExecutor(max_workers=4) as pool:
        scores = list(pool.map(run, jobs))
    if args.csv:
        with args.csv.open("w", newline="", encoding="utf8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["task","arm","status","turns","tokens","valid_bare_answer"])
            writer.writerows(sorted(scores))
    print("New API requests:", calls)


if __name__ == "__main__":
    main()
