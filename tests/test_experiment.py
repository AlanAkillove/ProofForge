import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from experiments import runner
from experiments.pilot import ARMS, CASES, grade, messages


class PilotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def execute(self, *args):
        with redirect_stdout(io.StringIO()):
            return runner.main(["--out", str(self.out), *args])

    def test_answers(self):
        expected = [-6, 40, None, 6, ["D", "B"], ["Y", "M", "L", "T"],
                    ["K", "Q", "R", "V", "S"], ["A"], "different", "equivalent",
                    "different", "equivalent", ["B"], [], ["A", "B"], ["B", "C"]]
        self.assertEqual(len(CASES), len(expected))
        for key, value in zip(CASES, expected):
            self.assertEqual(grade(key, json.dumps({"answer": value})), "pass", key)
            prompts = [messages(key, a) for a in ARMS]
            self.assertEqual(len({m[-1]["content"] for m in prompts}), 1)
            self.assertEqual(len({m[0]["content"] for m in prompts}), 4)
        self.assertEqual(grade("counter-1", '{"answer":2}'), "pass")
        self.assertEqual(grade("counter-1", '{"answer":10}'), "wrong")
        self.assertEqual(grade("dag-1", '{"answer":["B","D","D"]}'), "wrong")
        for text in [" ", '{"answer":true}', '{"answer":1,"answer":2}', "null"]:
            self.assertEqual(grade("counter-1", text), "invalid")

    @patch("experiments.runner.request", side_effect=AssertionError("network"))
    def test_offline(self, request):
        self.assertEqual(self.execute("--suite", "pilot"), 0)
        summary = json.loads(next(self.out.glob("mock-*/summary.json")).read_bytes())
        self.assertEqual(summary["recorded"], 64)
        self.assertFalse(summary["vs_baseline"])
        request.assert_not_called()

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake-test-secret")
    @patch("experiments.runner.request")
    def test_resume_and_limit(self, request):
        request.return_value = {"finish": "stop", "content": '{"answer":2}', "usage": {"total_tokens": 9}}
        args = ["--live", "--max-calls", "1"]
        self.execute(*args)
        self.execute(*args)
        self.assertEqual(request.call_count, 2)
        self.assertNotEqual(request.call_args_list[0], request.call_args_list[1])
        summary = json.loads(next(self.out.glob("live-*/summary.json")).read_bytes())
        self.assertEqual(summary["recorded"], 2)
        for path in self.out.rglob("*.json"):
            self.assertNotIn(b"fake-test-secret", path.read_bytes())
        request.side_effect = TimeoutError()
        self.assertEqual(self.execute(*args), 1)
        self.assertEqual(request.call_count, 3)

    def test_paired(self):
        rows = [{"arm": arm, "status": status, "case": key, "repeat": 0}
                for key, pair in enumerate([("pass", "invalid"), ("wrong", "pass"), ("wrong", "pass")])
                for arm, status in zip(["baseline", "adaptive"], pair)]
        diff = runner.summarize(rows[:-1])["vs_baseline"]["adaptive"]
        self.assertEqual((diff["paired"], diff["recovered"], diff["regressed"]), (2, 1, 1))
        self.assertAlmostEqual(runner.summarize(rows)["vs_baseline"]["adaptive"]["gain"], 1/3)

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake-test-secret")
    @patch("experiments.runner.http.client.HTTPSConnection")
    def test_adapter(self, connect):
        response = connect.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({
            "id": "test", "model": "test", "usage": {}, "choices": [
                {"finish_reason": "stop", "message": {"content": " ", "reasoning_content": "omit"}}]
        }).encode()
        result = runner.request({"model": "test"})
        self.assertNotIn("omit", str(result))
        self.assertEqual(grade("dag-1", result["content"]), "invalid")
        response.status = 401
        with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
            runner.request({})
