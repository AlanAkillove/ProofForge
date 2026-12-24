"""Pinned Theta excerpts, virtual files and independent checks for Research Bench."""
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .skill_profiles import ROOT

REV = "c475476fc28828ea94e95ca119b0a0d123e118e8"
ARMS = ("baseline", "v2", "v1", "v2-core")
SKILLS = {
    "audit": ("audit-formalization", "audit-formalization-fidelity", "meaning.md"),
    "search": ("find-counterexamples", "falsify-math-claim", None),
    "repair": ("formalize-lean", "formalize-proof-dag", "trace.md"),
}
QUESTIONS = {
    "audit": """Review a proposed deletion of just connectedAfterDelete_iff_N_indep.
Does graphicTheta_logConcavity_classification directly invoke it? Which theorem
does its proof call? Which named declarations still prove deletion-connectivity
implies independence and the converse? Is graphicTheta defined via the dual
model or independently built from graph walks? Give unqualified names.
Return {"direct":bool,"calls":str,"forward":str,"reverse":str,"via_dual":bool}.""",
    "search": """For integer 2 <= n <= 40 find the FIRST negative defect-two gap
h2^2 - h1*h3. Supply its Whitney index and exact signed gaps there and at
the preceding n. fCoeff n k = binomial(n,k+1) for k=1,2,3.
Return {"n":int,"index":int,"gap":int,"previous":int}.
Tool {"gap":[lo,hi]} returns exact gaps on at most 10 consecutive n in [1,40].""",
    "repair": """Restore the missing proof of defectOf_pred. Use only the supplied
definitions and Lean core. Return {"proof":[...]} with 1-5 tactic strings.
Allowed tactics: omega, rfl, simp, or unfold/simp/simp only with names
defectOf and/or rankM (e.g. unfold defectOf rankM or simp only [defectOf]).
Tool {"check":[...]} checks a candidate before submission.""",
}


def guidance(task, arm):
    current, legacy, ref = SKILLS[task]
    if arm == "baseline":
        return ""
    if arm == "v1":
        return (ROOT/"skills"/legacy/"SKILL.md").read_text(encoding="utf8")
    folder = ROOT/"skills-v2"/current
    core = (folder/"SKILL.md").read_text(encoding="utf8")
    if arm == "v2" and ref:
        return core + "\n" + (folder/"references"/ref).read_text(encoding="utf8")
    if arm == "v2":
        return core + "\n" + (ROOT/"skills"/legacy/"references"/
                              "falsification-report-template.yaml").read_text(encoding="utf8")
    return core


def excerpt(source, start, stop):
    i = source.index(start)
    return source[i:source.index(stop, i)].strip()


def fixtures(repo):
    def read(module):
        return subprocess.check_output([
            "git", "-C", str(repo), "show", f"{REV}:ThetaNNNOne/{module}.lean"
        ], env=dict(os.environ)).decode("utf8")

    card, graph, model, transfer, low = map(read, [
        "ThetaCographicCard", "ThetaGraph", "WhitneyIdentify", "WhitneyTransfer", "LowDegree"])
    rank = excerpt(transfer, "def rankM ", "\n\n")
    defect = excerpt(transfer, "def defectOf ", "\n\n")
    goal = excerpt(transfer, "private theorem defectOf_pred", " := by") + " := by"
    return {
        "audit": {
            "ThetaCographicCard": excerpt(card, "theorem N_indep_of_connected", "\n\n/--") +
            "\n" + excerpt(card, "theorem graphicTheta_logConcavity_classification", "\n\n"),
            "ThetaGraph": excerpt(graph, "theorem connected_of_N_indep", "\n  intro") +
            " …\n" + excerpt(graph, "noncomputable def graphicTheta", "\n\n"),
            "WhitneyIdentify": excerpt(model, "noncomputable def M ", "\n\n") +
            "\n" + excerpt(model, "noncomputable def whitneyNDual ", "\n\n"),
        },
        "search": {
            "LowDegree": "\n".join(excerpt(low, "theorem hCoeff_"+k+" ", " := by")
                                   for k in ("one", "two", "three")),
            "WhitneyTransfer": rank + "\n" + excerpt(transfer, "def whitneyOf ", "\n\n"),
        },
        "repair": {"Definitions": rank + "\n" + defect, "Goal": goal},
    }


def gap(n):
    a, b, c = (math.comb(n, k) for k in (2, 3, 4))
    x = 3*a + n**3
    y = 3*(a*a + b + n*n*a)
    z = a**3 + 6*a*b + 3*c + 3*n*a*a + 3*n*n*b
    return y*y - x*z


def witness():
    n = next(i for i in range(2, 41) if gap(i) < 0)
    return dict(n=n, index=3*n-4, gap=gap(n), previous=gap(n-1))


def check(files, proof, lean):
    # Finite tactic grammar. Never execute arbitrary model-supplied Lean or shell.
    name = r"(?:rankM|defectOf)"
    tactic = rf"omega|rfl|simp|unfold {name}(?: {name})?|simp(?: only)? \[{name}(?:, *{name})?\]"
    if not (isinstance(proof, list) and 1 <= len(proof) <= 5 and all(
            isinstance(s, str) and re.fullmatch(tactic, s) for s in proof)):
        return "invalid tactics"
    source = files["Definitions"] + "\n" + files["Goal"] + "\n  " + "\n  ".join(proof)
    with tempfile.TemporaryDirectory() as temp:
        (Path(temp)/"Task.lean").write_text(source+"\n", encoding="utf8")
        env = {k:v for k,v in os.environ.items() if k.upper() not in
               {"DEEPSEEK_API_KEY", "LEAN_PATH", "LEAN_SRC_PATH"}}
        p = subprocess.run([lean, "Task.lean"], cwd=temp, env=env, capture_output=True,
                           timeout=120, encoding="utf8", errors="replace")
        if p.returncode < 0 or p.returncode > 1:
            raise RuntimeError("Lean process failed")
        return "ok" if not p.returncode else "rejected: " + (p.stdout+p.stderr)[:800]


def grade(task, files, answer, lean):
    if not isinstance(answer, dict):
        return False
    if task == "repair":
        return set(answer) == {"proof"} and check(files, answer["proof"], lean) == "ok"
    expected = witness() if task == "search" else dict(
        direct=False, calls="whitneyNDual_logConcavity_classification",
        forward="N_indep_of_connected", reverse="connected_of_N_indep", via_dual=True)
    return answer == expected and all(type(answer[k]) is type(v) for k,v in expected.items())
