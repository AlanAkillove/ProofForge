from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments import theta as t
from experiments import theta_run as run


class ThetaTests(unittest.TestCase):
    def test_gap_against_defect_two_identity(self):
        for n in range(1, 41):
            phi = -2*n**6 + 54*n**5 - 84*n**4 + 49*n**3 - 14*n*n - n + 2
            self.assertEqual(16*t.gap(n), n*n*(n-1)*phi)
        self.assertEqual(t.witness(), dict(n=26, index=74, gap=-14546142650, previous=6568923750))
        for change in ({"n":26.0}, {"index":2}, {"gap":0}, {"extra":1}):
            self.assertFalse(t.grade("search", {}, t.witness() | change, None))

    def test_separate_guidance(self):
        for task in t.SKILLS:
            self.assertEqual(len({t.guidance(task, arm) for arm in t.ARMS}), 4)
            self.assertEqual(t.guidance(task, "baseline"), "")

    def test_tools(self):
        files = {"A":"example"}
        for action in ({"read":["../README.md"]}, {"read":[{}]}, {"gap":[1,11]},
                       {"gap":[True,5]}, {"gap":[40,41]}, {"check":["omega"]},
                       {"read":["A"],"gap":[1,2]}):
            self.assertEqual(run.tool("search",files,action,None), "invalid action")
        self.assertEqual(run.tool("search",files,{"gap":[1,1]},None), {"1":0})
        self.assertEqual(run.tool("audit",files,{"read":["A"]},None), files)

    @patch("experiments.theta.subprocess.run")
    def test_untrusted_lean(self, process):
        for value in ([], ["sorry"], ["omega\n#eval 2"], ["run_tac"], ["omega"]*6, "omega"):
            self.assertFalse(t.grade("repair", {}, {"proof":value}, None))
        process.assert_not_called()

    def test_turn_limit_and_incomplete(self):
        def play(actions, strict=False):
            queue = iter(actions)
            def fetch(_):
                value = next(queue)
                if value is None:
                    return None
                return dict(content=json.dumps(value),finish="stop",usage={"total_tokens":7})
            return run.episode("search","baseline",{},None,fetch,strict)
        self.assertEqual(play([{}]*5), ("exhausted",5,35))
        self.assertEqual(play([{},None]), ("pending",1,7))
        self.assertEqual(play([{"gap":[21,30]},{"final":t.witness()}]), ("pass",2,14))
        self.assertEqual(play([t.witness()]), ("pass",1,7))
        self.assertEqual(play([t.witness(),None], strict=True), ("pending",1,7))
        self.assertEqual(play([t.witness() | {"n":27}, t.witness()]), ("wrong",1,7))
        self.assertEqual(play([{"final":{"n":26}}]), ("format",1,7))
        self.assertEqual(play([t.witness() | {"read":[]},None]), ("pending",1,7))

    def test_audit_pair(self):
        for task, other in (("case01","case02"),("case02","case01")):
            answer = t.expected_answer(task)
            self.assertTrue(t.grade(task,{},answer,None))
            self.assertFalse(t.grade(other,{},answer,None))
            self.assertFalse(t.grade(task,{},answer | {"classification":1},None))
            self.assertEqual(t.QUESTIONS[task], t.QUESTIONS[other])
            for arm in t.ARMS:
                self.assertEqual(t.guidance(task,arm), t.guidance(other,arm))
            self.assertIn("(N n).Indep I → ConnectedAfterDelete hn I",
                          run.prompt(task,"baseline",{},explicit=True)[1]["content"])

    @unittest.skipUnless(os.getenv("THETA_SOURCE"), "optional pinned project")
    @patch("experiments.theta_run.request", side_effect=AssertionError("offline only"))
    def test_published_replays(self, request):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/"scores.csv"
            for name, flags in (
                ("theta-results", ["--strict"]),
                ("theta-rescored", []),
                ("theta-pair-results", ["--paired"]),
                ("theta-explicit-results", ["--paired","--explicit"]),
            ):
                args = ["theta_run", "--source", os.environ["THETA_SOURCE"],
                        "--replay", "--csv", str(out), *flags]
                with self.subTest(name=name), patch("sys.argv", args), redirect_stdout(io.StringIO()):
                    run.main()
                    gold = t.ROOT/"experiments"/(name+".csv")
                    self.assertEqual(out.read_text(), gold.read_text())
        request.assert_not_called()

    @unittest.skipUnless(os.getenv("THETA_SOURCE"), "optional pinned project")
    def test_pinned(self):
        pair = t.paired_fixtures(os.environ["THETA_SOURCE"])
        self.assertNotIn("ncard_le_three_of_connected", str(pair["case01"]))
        self.assertIn("ncard_le_three_of_connected", str(pair["case02"]))
        for files in pair.values():
            self.assertNotIn("N_indep_of_connected", str(files))
            self.assertNotIn("connectedAfterDelete_iff_N_indep", str(files))
            self.assertIn("whitneyNDual_logConcavity_classification n hn", str(files))
        files = t.fixtures(os.environ["THETA_SOURCE"])
        self.assertNotIn("connectedAfterDelete_iff_N_indep", str(files["audit"]))
        self.assertNotIn("omega", str(files["repair"]))
        self.assertNotIn("26", str(files["search"]))
        self.assertEqual(t.check(files["repair"],["unfold defectOf","omega"],"lean"), "ok")
        self.assertTrue(t.check(files["repair"],["rfl"],"lean").startswith("rejected:"))
