"""Frozen Lean-core repeat study. Defaults to offline preflight."""
import argparse
import csv
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
from threading import Lock

from .runner import encode, request
from .theta import ROOT, guidance
from .theta_lab import ARMS, valid
from .theta_run import SETTINGS, TURNS, tool

DEFS = """def rankM (n : Nat) := 3*n - 2
def defectOf (n i : Nat) := rankM n - i
def whitneyOf (n i : Nat) := rankM n - i
"""
GOALS = {
    "mirror": ["""theorem mirror (n i : Nat) (lo : 1 ≤ i) (hi : i + 1 ≤ rankM n) :
  defectOf n (i-1) + defectOf n (i+1) = 2 * defectOf n i := by"""],
    "transfer": ["""theorem transfer (n i : Nat) (hn : 26 ≤ n) (hi : i + 1 ≤ rankM n)
    (W : Nat → Prop) (hW : ∀ i, i + 1 ≤ rankM n → (W i ↔ defectOf n i ≠ 2)) :
    W i ∨ W (i-1) := by"""],
    "chain": ["""theorem helper (n : Nat) (hn : 26 ≤ n) :
    1 ≤ whitneyOf n 2 ∧ whitneyOf n 2 + 1 ≤ rankM n := by""",
              """theorem result (n : Nat) (hn : 26 ≤ n) (W : Nat → Prop)
    (hW : ∀ i, 1 ≤ i ∧ i + 1 ≤ rankM n → W i) : W (whitneyOf n 2) := by"""],
}
REF = {
    "mirror": [["unfold defectOf", "omega"]],
    "transfer": [["rw [hW i hi, hW (i-1) (by omega)]", "unfold defectOf rankM", "omega"]],
    "chain": [["unfold whitneyOf rankM", "omega"], ["exact hW (whitneyOf n 2) (helper n hn)"]],
}
FAULTS = [["unfold whitneyOf", "omega"], ["exact hW (whitneyOf n 2) hn"]]
REPEATS = 3
HERE = Path(__file__).parent
RULES = """Five turns including submission. One JSON object per turn.
Read any files together via {"read":["name",...]}. Check via {"check":P} or submit
via {"proof":P}. P is an array of arrays, one array of 1-8 tactic strings per
theorem in order, no leading by. A check never submits. Use Lean core.
Only use names in the statements, local names starting with h, natural numbers
up to three digits, basic arithmetic and logical notation, and these keywords:
rw simp only unfold omega exact apply refine have show by constructor intro
true_and and_true not_false_eq_true at. No dots, semicolons or bullets.
Do not edit statements. No external commands."""


def allowed(task, proof):
    if not isinstance(proof, list) or len(proof) != len(GOALS[task]):
        return False
    for lines in proof:
        if not isinstance(lines, list) or not all(isinstance(s,str) for s in lines):
            return False
        # The only extra identifier, helper, is already an allowed h-name.
        if not valid(lines, expanded=True, allow_at=True):
            return False
    return True


@lru_cache(maxsize=256)
def compile_source(source):
    env = {k:v for k,v in os.environ.items() if k.upper() not in
           {"LEAN_PATH", "LEAN_SRC_PATH", "DEEPSEEK_API_KEY"}}
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder)/"Trial.lean").write_text(source, encoding="utf8")
        p = subprocess.run([shutil.which("lean"),"Trial.lean"], cwd=folder, env=env,
                           capture_output=True, encoding="utf8", errors="replace", timeout=120)
    if p.returncode == 0:
        return "ok"
    if p.returncode != 1 or "error" not in p.stdout:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout[:1200]


def check(task, proof):
    if not allowed(task, proof):
        return "syntax"
    source = DEFS + "\n".join(goal + "\n  " + "\n  ".join(lines)
                              for goal,lines in zip(GOALS[task],proof))
    return compile_source(source + "\n")


def prepare():
    version = subprocess.check_output(["lean","--version"], text=True).strip()
    if "version 4.31.0," not in version:
        raise RuntimeError(version)
    files = {}
    for task, goals in GOALS.items():
        result = check(task, REF[task])
        if result != "ok":
            raise RuntimeError(result)
        files[task] = {"Definitions":DEFS, "Target":"\n\n".join(goals)}
    for i in range(2):
        one = REF["chain"].copy()
        one[i] = FAULTS[i]
        if check("chain", one) in ("ok","syntax"):
            raise RuntimeError("Invalid negative control")
    files["chain"]["Broken"] = json.dumps(FAULTS)
    files["chain"]["Diagnostic"] = check("chain", FAULTS)
    return files


def prompt(task, arm, files):
    instruction = "" if arm == "baseline" else guidance("repair","v2")
    if arm == "ordered":
        instruction += ("\nFollow this fixed order. First read only Target. Next read all "
                        "remaining files. Then check your proof before submitting.")
    goal = "Repair both proofs." if task == "chain" else "Prove Target."
    return [dict(role="system",content=instruction+"\n"+RULES),
            dict(role="user",content=goal+" Files: "+", ".join(files))]



def episode(job, files, fetch):
    task, arm, sample = job
    messages = prompt(task,arm,files)
    tokens = reads = checks = rejected = first = 0
    actions = []
    status = "exhausted"
    for turn in range(1,TURNS+1):
        row = fetch(job, turn, dict(SETTINGS, messages=messages))
        if row is None:
            status = "pending"
            break
        actions.append(dict(task=task,arm=arm,sample=sample,turn=turn,**row))
        tokens += row["tokens"]
        if row["finish"] != "stop":
            status = row["finish"]
            break
        action = row["action"]
        if isinstance(action, dict) and set(action) in ({"check"},{"proof"}):
            submit = "proof" in action
            checks += int(not submit)
            result = check(task, next(iter(action.values())))
            if result == "ok" and not first:
                first = turn
            rejected += int(result == "syntax")
            if submit:
                status = {"ok":"pass","syntax":"syntax"}.get(result,"wrong")
                break
        else:
            result = tool(task,files,action,None)
            reads += int(isinstance(result,dict))
        messages.extend([dict(role="assistant",content=json.dumps(action,ensure_ascii=False)),
                         dict(role="user",content=json.dumps(result,ensure_ascii=False)
                              + f"\nTurns left including submission: {TURNS-turn}")])
    return (*job,status,len(actions),tokens,reads,checks,rejected,first), actions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live",action="store_true")
    mode.add_argument("--replay",action="store_true")
    parser.add_argument("--max-calls",type=int,default=0)
    parser.add_argument("--out",type=Path,default=ROOT.parent/"proofforge-runs"/"repeat")
    parser.add_argument("--save",type=Path,help="New directory for scores and actions")
    args = parser.parse_args()
    if args.live and (args.max_calls < 1 or not os.getenv("DEEPSEEK_API_KEY")):
        parser.error("Set DEEPSEEK_API_KEY and --max-calls")
    if args.save and args.save.exists():
        parser.error("Choose an unused --save path")
    files = prepare()
    jobs = [(task,arm,k) for task in GOALS for arm in ARMS for k in range(1,REPEATS+1)]
    random.Random(2026).shuffle(jobs)
    history = {}
    if args.replay:
        for line in (HERE/"repeat-data/actions.jsonl").read_bytes().splitlines():
            item = json.loads(line)
            key = tuple(item.pop(k) for k in ("task","arm","sample","turn"))
            history[key] = item
    lock = Lock()
    calls = 0

    def fetch(job,turn,payload):
        nonlocal calls
        if args.replay:
            return history[(*job,turn)]
        digest = hashlib.sha256(encode([job,turn,payload,files[job[0]]])).hexdigest()
        path = args.out/(digest+".json")
        if path.exists():
            return json.loads(path.read_bytes())
        with lock:
            if not args.live or calls >= args.max_calls:
                return None
            calls += 1
        response = request(payload)
        try:
            action = json.loads(response["content"])
        except (TypeError,ValueError,RecursionError):
            action = None
        row = dict(action=action,finish=response["finish"],tokens=response["usage"]["total_tokens"])
        path.parent.mkdir(parents=True,exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(encode(row))
        temp.replace(path)
        return row

    def run(job):
        score, actions = episode(job,files[job[0]],fetch)
        print(*score,flush=True)
        return score,actions

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = sorted(pool.map(run,jobs))
    if args.save:
        args.save.mkdir(parents=True)
        with (args.save/"scores.csv").open("w",newline="",encoding="utf8") as stream:
            writer = csv.writer(stream,lineterminator="\n")
            writer.writerow("task arm sample status turns tokens reads checks syntax_rejections first_valid".split())
            writer.writerows(score for score,_ in results)
        with (args.save/"actions.jsonl").open("wb") as stream:
            for _, actions in results:
                for action in actions:
                    stream.write(encode(action)+b"\n")
    print("New requests",calls)


if __name__ == "__main__":
    main()

