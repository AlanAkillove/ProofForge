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
    folder = ROOT/"experiments/fixtures/rc2"/current
    core = (folder/"SKILL.md.txt").read_text(encoding="utf8")
    if arm == "v2" and ref:
        return core + "\n" + (folder/"references"/(ref+".txt")).read_text(encoding="utf8")
    if arm == "v2":
        return core + "\n" + (ROOT/"skills"/legacy/"references"/
                              "falsification-report-template.yaml").read_text(encoding="utf8")
    return core


def excerpt(source, start, stop):
    i = source.index(start)
    return source[i:source.index(stop, i)].strip()


def read_module(repo, module):
    return subprocess.check_output([
        "git", "-C", str(repo), "show", f"{REV}:ThetaNNNOne/{module}.lean"
    ], env=dict(os.environ)).decode("utf8")


def fixtures(repo):
    card, graph, model, transfer, low = map(lambda m: read_module(repo, m), [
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


def expected_answer(task):
    if task == "search":
        return witness()
    if task == "repair":
        return {"proof": []}
    if task in PAIR:
        return dict(classification=True, reverse="connected_of_N_indep",
                    injection="injOn_of_connected", criterion="N_indep_iff'",
                    bound="ncard_le_three_of_connected" if PAIR[task] else None)
    if task != "audit":
        raise ValueError(task)
    return dict(direct=False, calls="whitneyNDual_logConcavity_classification",
                forward="N_indep_of_connected", reverse="connected_of_N_indep", via_dual=True)


def grade(task, files, answer, lean):
    if not isinstance(answer, dict):
        return False
    if task == "repair":
        return set(answer) == {"proof"} and check(files, answer["proof"], lean) == "ok"
    expected = expected_answer(task)
    return answer == expected and all(type(answer[k]) is type(v) for k,v in expected.items())


# Both snapshots remove the bundled equivalence and its forward wrapper.
PAIR = {"case01": False, "case02": True}
for case in PAIR:
    SKILLS[case] = SKILLS["audit"]
    QUESTIONS[case] = """Audit a reduced Lean project. Treat the excerpts as the complete
list of available bridge lemmas. Does the displayed final classification still
follow from its cited model theorem? For ConnectedAfterDelete ↔ independence,
identify the reverse implication, the injection lemma, the independence criterion
using I.ncard, and the lemma supplying the required cardinality bound from
connectivity and injection. Use unqualified declaration names or null if absent.
Do not infer missing declarations from the original repository. No new lemmas.
Return {"classification":bool,"reverse":str|null,"injection":str|null,
"criterion":str|null,"bound":str|null}."""


def variant(card, case):
    start = "theorem N_indep_of_connected" if PAIR[case] else "theorem ncard_le_three_of_connected"
    end = card.index("theorem graphicTheta_logConcavity_classification")
    return card[:card.index(start)] + card[end:]


def paired_fixtures(repo):
    card, graph, dual, cographic, model = (read_module(repo, m) for m in (
        "ThetaCographicCard", "ThetaGraph", "DualMatroid", "ThetaCographic", "WhitneyIdentify"))

    def signature(source, name):
        return excerpt(source, "theorem " + name + " ", " := by")

    pairs = {}
    for case in PAIR:
        reduced = variant(card, case)
        names = re.findall(r"^theorem (\w+) ", reduced, re.MULTILINE)
        pairs[case] = {
            "ThetaGraph": signature(graph, "connected_of_N_indep"),
            "DualMatroid": signature(dual, "N_indep_iff") + "\n" + signature(dual, "N_indep_iff'"),
            "ThetaCographic": signature(cographic, "injOn_of_connected"),
            "WhitneyIdentify": excerpt(model, "theorem whitneyNDual_logConcavity_classification", " :=\n"),
            "ThetaCographicCard": "\n".join(
                [signature(reduced, n) for n in names if n == "ncard_le_three_of_connected"]
                + [excerpt(reduced, "theorem graphicTheta_logConcavity_classification", "\n\n")]),
        }
    return pairs
