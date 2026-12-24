import json
import os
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
        def play(actions):
            queue = iter(actions)
            def fetch(_):
                value = next(queue)
                if value is None:
                    return None
                return dict(content=json.dumps(value),finish="stop",usage={"total_tokens":7})
            return run.episode("search","baseline",{},None,fetch)
        self.assertEqual(play([{}]*5), ("exhausted",5,35))
        self.assertEqual(play([{},None]), ("pending",1,7))
        self.assertEqual(play([{"gap":[21,30]},{"final":t.witness()}]), ("pass",2,14))

    @unittest.skipUnless(os.getenv("THETA_SOURCE"), "optional pinned project")
    def test_pinned(self):
        files = t.fixtures(os.environ["THETA_SOURCE"])
        self.assertNotIn("connectedAfterDelete_iff_N_indep", str(files["audit"]))
        self.assertNotIn("omega", str(files["repair"]))
        self.assertNotIn("26", str(files["search"]))
        self.assertEqual(t.check(files["repair"],["unfold defectOf","omega"],"lean"), "ok")
        self.assertTrue(t.check(files["repair"],["rfl"],"lean").startswith("rejected:"))
