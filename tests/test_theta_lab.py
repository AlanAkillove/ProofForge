import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from experiments import theta_lab as lab
from experiments import theta_run as run


class LabTests(unittest.TestCase):
    def test_language(self):
        for lines in lab.REFERENCE.values():
            self.assertTrue(lab.valid(lines))
        for lines in (["sorry"], ["exact ?_"], ["omega\n#eval 1"], ["run_tac"],
                      ["unfold defectOf --"], ["omega"]*9, [], "omega", [None],
                      ["exact whitneyNDual_logConcavity_classification n hn"]):
            self.assertFalse(lab.valid(lines))
            self.assertFalse(lab.valid(lines, expanded=True))
        draft = ["have hn1 : 1 ≤ n ∧ 26 ≤ n := by omega"]
        self.assertFalse(lab.valid(draft))
        self.assertTrue(lab.valid(draft, expanded=True))
        self.assertTrue(lab.valid(["unfold defectOf at h"], expanded=True, allow_at=True))
        self.assertFalse(lab.valid(["unfold defectOf at h"], expanded=True))

    def test_domains(self):
        grade = lab.Lab.grade
        bad = dict(equivalent=False, n=26, i=74)
        good = dict(equivalent=True, n=None, i=None)
        for task, truth, other in (("audit1",bad,good), ("audit2",good,bad)):
            self.assertTrue(grade(None,task,truth))
            self.assertFalse(grade(None,task,other))
            self.assertFalse(grade(None,task,truth | {"equivalent":int(truth["equivalent"])}))
        self.assertFalse(grade(None,"audit1",bad | {"i":75}))
        self.assertEqual(lab.tool(None,"audit1",{"rank":26}),76)
        for task, action in (("audit2",{"rank":True}), ("derive",{"rank":26}),
                             ("audit1",{"rank":26,"check":[]})):
            self.assertEqual(lab.tool(None, task, action), "invalid action")

    def test_matched_questions(self):
        for task in lab.TASKS:
            prompts = [lab.messages(task,a,{"Definitions":""}) for a in lab.ARMS]
            self.assertEqual(len({p[1]["content"] for p in prompts}),1)
            self.assertEqual(len({p[0]["content"] for p in prompts}),3)
            self.assertIn("fixed order",prompts[-1][0]["content"])

    def test_isolate_syntax(self):
        def fetch(payload):
            return dict(content=json.dumps({"proof":["sorry"]}), finish="stop",
                        usage={"total_tokens":1})
        stub = SimpleNamespace(expanded=False, allow_at=False)
        self.assertEqual(run.episode("derive","baseline",{},None,fetch,lab=stub),
                         ("syntax",1,1))

    @unittest.skipUnless(os.getenv("THETA_BUILD"), "requires built Lean project")
    @patch("experiments.theta_run.request", side_effect=AssertionError("offline only"))
    def test_replay(self, request):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"results.csv"
            for suite, flags in (("lab",["--lab"]), ("derive",["--derive","--before-at"]),
                                 ("derive-fixed",["--derive"])):
                args = ["theta_run","--source",os.environ["THETA_BUILD"],*flags,
                        "--replay","--csv",str(path)]
                with patch("sys.argv",args), redirect_stdout(io.StringIO()):
                    run.main()
                gold = lab.t.ROOT/"experiments"/f"theta-{suite}-results.csv"
                self.assertEqual(path.read_text(), gold.read_text())
        request.assert_not_called()
