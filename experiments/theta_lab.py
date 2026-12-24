"""Executable Theta tasks. Only a small, closed Lean vocabulary reaches the compiler."""
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import theta as t

TASKS = ("derive", "repair", "audit1", "audit2")
ARMS = ("baseline", "adaptive", "ordered")
POINT = """theorem point {W : Nat → Nat → Nat} (hW : WhitneyIdentifies W)
    {n i : Nat} (hn : 26 ≤ n) (lo : 1 ≤ i) (hi : i + 1 ≤ rankM n) :
    (W n i * W n i ≥ W n (i - 1) * W n (i + 1)) ↔ i ≠ rankM n - 2 := by"""
HEADER = "import ThetaNNNOne.WhitneyTransfer\nnamespace ThetaNNNOne\n"
REFERENCE = {
    "derive": ["rw [whitney_logConcave_classified hW (by omega) lo hi]", "unfold defectOf", "omega"],
    "repair": ["exact whitney_logConcavity_classification whitneyIdentifies_whitneyNDual n hn"],
}
BROKEN = "exact whitney_logConcavity_classification n hn"
BOUNDS = {"audit1":"i < whitneyOf n 2", "audit2":"i < rankM n"}
PROOF = """Return {"proof":["tactic",...]} with 1-8 flat Lean tactic lines without initial by.
Check a draft with {"check":["tactic",...]}. Only use names from the excerpts,
locals h0 through h99, rw, simp only, unfold, omega, exact, apply, refine, have,
show, by. No dots, semicolons, bullets, comments or commands. Use ASCII <= or ≤."""
AUDIT = """The paper requires the displayed pointwise equivalence for EVERY
positive interior rank i (1 ≤ i and i + 1 ≤ rankM n), for all n ≥ 26.
The candidate compiles. Does its domain exactly match the paper?
Return {"equivalent":bool,"n":int|null,"i":int|null}. Give the lexicographically
first separating pair (n,i), or two nulls for identical domains.
Tool {"rank":n} returns rankM n for n in [26,100]."""


def messages(task, arm, files, expanded=False):
    proof = task in REFERENCE
    text = "" if arm == "baseline" else t.guidance("repair" if proof else "audit", "v2")
    question = AUDIT
    if task == "derive":
        question = "Prove Target from the available WhitneyTransfer declarations. " + PROOF
    if task == "repair":
        question = "Repair the failing proof in WhitneyIdentify without editing any statement. " + PROOF
    if expanded:
        question += ("\nArithmetic and logical symbols are allowed, as are local names starting "
                     "with h, constructor, intro, true_and, and_true, not_false_eq_true. "
                     "Submit proof by turn five. A check is not a submission.")
    if arm == "ordered":
        first = "WhitneyIdentify and Diagnostic" if task == "repair" else "Target"
        last = "check your proof" if proof else "query rank at the lower boundary"
        text += (f"\nFollow this fixed order. First read only {first}. "
                 f"Next read the remaining excerpts. Then {last} before submitting.")
    return [
        dict(role="system",content=text + """
Benchmark rules take priority. Five turns including submission. One JSON object per turn.
Read any listed excerpts together with {"read":["name",...]}. You may also use the
task tool or submit the answer object directly. Only the listed files are available."""),
        dict(role="user",content=question + "\nFiles: " + ", ".join(files)),
    ]


def tool(lab, task, action):
    if isinstance(action, dict) and len(action) == 1:
        if task in REFERENCE and "check" in action:
            return lab.check(task, action["check"])
        n = action.get("rank")
        if task in BOUNDS and type(n) is int and 26 <= n <= 100:
            return 3*n-2
    return "invalid action"


def candidate(task):
    return POINT.replace("point ", "candidate ").replace("i + 1 ≤ rankM n", BOUNDS[task])


def valid(lines, expanded=False, allow_at=False):
    if not isinstance(lines, list) or not 1 <= len(lines) <= 8:
        return False
    words = set("""rw simp only unfold omega exact apply refine have show by
        hW hn lo hi n i W rankM defectOf whitneyOf whitneyNDual
        whitneyIdentifies_whitneyNDual whitney_logConcavity_classification
        whitney_logConcave_classified whitney_unique_failure
        whitney_logConcave_of_le_twenty_five Nat""".split())
    alphabet = r"a-zA-Z0-9_ ≤<>=:(),\[\]≠→\-"
    local = "h[0-9]{1,2}"
    if expanded:
        alphabet += "↔∧∨¬≥+*⟨⟩ℕ"
        local = "h[a-zA-Z0-9_]{0,24}"
        words.update("constructor intro true_and and_true not_false_eq_true".split())
        if allow_at:
            words.add("at")
    for line in lines:
        if not isinstance(line, str) or not re.fullmatch("["+alphabet+"]{1,200}", line):
            return False
        if "--" in line or re.search(r"\d{4}", line):
            return False
        if any(w not in words and not re.fullmatch(local, w)
               for w in re.findall("[a-zA-Z_][a-zA-Z_0-9]*", line)):
            return False
    return True


def source_files(repo):
    transfer = t.read_module(repo, "WhitneyTransfer")
    identify = t.read_module(repo, "WhitneyIdentify")
    def signature(name):
        return t.excerpt(transfer, "theorem " + name + " ", " := by")
    definitions = "\n".join(t.excerpt(transfer, "def " + name + " ", "\n\n")
                            for name in ("rankM", "defectOf", "whitneyOf", "WhitneyIdentifies"))
    facts = "\n".join(signature(name) for name in (
        "whitney_logConcave_classified", "whitney_unique_failure",
        "whitney_logConcave_of_le_twenty_five", "whitney_logConcavity_classification"))
    start = "theorem whitneyNDual_logConcavity_classification"
    goal = t.excerpt(identify, start, " :=\n") + " := by"
    context = t.excerpt(identify, "theorem whitneyIdentifies_whitneyNDual", " := by")
    files = {}
    for task in TASKS:
        files[task] = {"Definitions": definitions, "WhitneyTransfer": facts}
        if task == "repair":
            files[task]["WhitneyIdentify"] = context + "\n" + goal + "\n  " + BROKEN
        else:
            files[task]["Target"] = POINT if task == "derive" else candidate(task)
    # Keep the original module and its downstream declarations, replacing only one proof.
    old = t.excerpt(identify, start, "\n\n/--")
    return files, identify.replace(old, goal + "\n  PROOF_HERE")


class Lab:
    def __init__(self, repo, expanded=False, allow_at=False):
        self.expanded = expanded
        self.allow_at = allow_at
        repo = Path(repo).resolve()
        self.files, self.repair = source_files(repo)
        self.lean = shutil.which("lean")
        if not self.lean or "version 4.31.0," not in subprocess.check_output(
                [self.lean, "--version"], text=True):
            raise RuntimeError("Use Lean 4.31.0")
        git = ["git", "-C", str(repo)]
        if subprocess.check_output([*git, "rev-parse", "HEAD"], env=dict(os.environ)).decode().strip() != t.REV:
            raise RuntimeError("Wrong Theta revision")
        subprocess.run([*git, "diff", "--exit-code", "HEAD", "--"], env=dict(os.environ), check=True)
        packages = json.loads((repo/"lake-manifest.json").read_bytes())["packages"]
        roots = [repo] + [repo/".lake/packages"/p["name"] for p in packages]
        self.paths = os.pathsep.join(str(r/".lake/build/lib/lean") for r in roots)

    @lru_cache(maxsize=128)
    def compile(self, source):
        env = {k:v for k,v in os.environ.items() if k.upper() not in
               {"DEEPSEEK_API_KEY","LEAN_SRC_PATH"}}
        env["LEAN_PATH"] = self.paths
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/"Task.lean").write_text(source, encoding="utf8")
            result = subprocess.run([self.lean, "Task.lean"], cwd=folder, env=env,
                                    encoding="utf8", errors="replace", timeout=180,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode == 0:
            return "ok"
        if result.returncode != 1 or "error" not in result.stdout:
            raise RuntimeError(result.stdout[:800])
        return result.stdout[:1000]

    def check(self, task, lines):
        if task not in REFERENCE or not valid(lines, self.expanded, self.allow_at):
            return "unsupported proof syntax"
        proof = "\n  ".join(lines)
        if task == "repair":
            return self.compile(self.repair.replace("PROOF_HERE", proof))
        return self.compile(HEADER + POINT + "\n  " + proof + "\nend ThetaNNNOne\n")

    def preflight(self):
        for task, lines in REFERENCE.items():
            result = self.check(task, lines)
            if result != "ok":
                raise RuntimeError(result)
            print(task, result, flush=True)
        error = self.check("repair", [BROKEN])
        if "mismatch" not in error.lower():
            raise RuntimeError(error)
        self.files["repair"]["Diagnostic"] = error
        print(error, flush=True)
        for task in BOUNDS:
            proof = "\n  unfold whitneyOf at hi\n  " if task == "audit1" else "\n  "
            source = HEADER + candidate(task) + proof + "\n  ".join([
                "rw [whitney_logConcave_classified hW (by omega) lo (by omega)]",
                "unfold defectOf", "omega", "end ThetaNNNOne"])
            result = self.compile(source)
            if result != "ok":
                raise RuntimeError(result)
            print(task, result, flush=True)

    def grade(self, task, answer):
        if task in REFERENCE:
            return self.check(task, answer["proof"]) == "ok"
        expected = (dict(equivalent=False, n=26, i=74) if task == "audit1"
                    else dict(equivalent=True, n=None, i=None))
        return answer == expected and all(type(answer[k]) is type(v) for k,v in expected.items())


def review(repo):
    """Independently check the domain keys and last proof drafts, without rescoring."""
    lab = Lab(repo, expanded=True, allow_at=True)
    source = HEADER + """
example (n i : Nat) : (i < rankM n) ↔ (i + 1 ≤ rankM n) := by omega
example : 1 ≤ 74 ∧ 74 + 1 ≤ rankM 26 ∧ ¬ 74 < whitneyOf 26 2 := by decide
example (i : Nat) (hi : i < 74) : i < whitneyOf 26 2 := by
  unfold whitneyOf rankM
  omega
end ThetaNNNOne
"""
    result = lab.compile(source)
    if result != "ok":
        raise RuntimeError(result)
    print("Domain certificates accepted", flush=True)
    for line in Path(__file__).with_name("theta-lab-actions.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        if row["task"] == "derive" and row["turn"] == 5:
            key, proof = next(iter(row["action"].items()))
            print(row["arm"], key, lab.check("derive", proof), flush=True)
    for line in Path(__file__).with_name("theta-derive-actions.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        if row["arm"] == "ordered" and row["turn"] >= 3:
            key, proof = next(iter(row["action"].items()))
            print("repeat", row["turn"], key, lab.check("derive", proof), flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    review(parser.parse_args().source)
