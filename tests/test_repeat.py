import csv
import json
import os
import unittest
from unittest.mock import patch

from experiments import repeat as r


class RepeatTests(unittest.TestCase):
    def test_fixed_language(self):
        for task, proof in r.REF.items():
            self.assertTrue(r.allowed(task, proof))
        for answer in ([], ["omega"], [["sorry"]], [["omega\n#eval 1"]], [["omega"]]*2):
            self.assertFalse(r.allowed("mirror",answer))
        self.assertFalse(r.allowed("chain", [["omega"]]))

    def test_equal_question(self):
        for task in r.GOALS:
            prompts = [r.prompt(task, arm, {"Target":"x"}) for arm in r.ARMS]
            self.assertEqual(len({p[1]["content"] for p in prompts}), 1)
            self.assertEqual(len({p[0]["content"] for p in prompts}), 3)

    @patch("experiments.repeat.compile_source",return_value="ok")
    def test_checks_do_not_submit(self, compile_source):
        def fetch(job, turn, payload):
            return dict(action={"check":r.REF["mirror"]},tokens=2,finish="stop")
        score,_ = r.episode(("mirror","baseline",1),{},fetch)
        self.assertEqual(score[3:],("exhausted",5,10,0,5,0,1))

    def test_records(self):
        folder = r.HERE/"repeat-data"
        with (folder/"scores.csv").open() as f:
            scores = list(csv.DictReader(f))
        data = [json.loads(x) for x in (folder/"actions.jsonl").read_bytes().splitlines()]
        def key(row):
            return row["task"],row["arm"],int(row["sample"])
        expected = {(task,arm,k) for task in r.GOALS for arm in r.ARMS for k in range(1,4)}
        self.assertEqual({key(s) for s in scores},expected)
        self.assertEqual(len(scores),len(expected))
        self.assertEqual({key(a) for a in data},expected)
        for s in scores:
            rows = [a for a in data if key(a)==key(s)]
            self.assertEqual([a["turn"] for a in rows],list(range(1,int(s["turns"])+1)))
            self.assertEqual(sum(a["tokens"] for a in rows),int(s["tokens"]))
            self.assertNotEqual(s["status"],"pending")

    @unittest.skipUnless(os.getenv("THETA_SOURCE"), "requires Lean 4.31.0")
    def test_preflight(self):
        files = r.prepare()
        self.assertIn("mismatch",files["chain"]["Diagnostic"])
        self.assertNotIn("proof",files["mirror"]["Target"])
