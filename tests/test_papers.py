import io
import json
import os
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch

from experiments import calibration, compare, papers, runner
from experiments.build_papers import build


def possible(kind, d):
    if kind == "match":
        free = d["n"]-2
        return any(papers.check(kind, d, d["fixed"]["0"]+d["fixed"]["1"]+"".join(s))
                   for s in product("ABC", repeat=free))
    if kind == "strong":
        # Cover the edges with k induced matchings, independent of the coloring search.
        edges = list(map(set, d["edges"]))
        masks = []
        for mask in range(1, 1 << len(edges)):
            vertices = set().union(*(e for i, e in enumerate(edges) if mask >> i & 1))
            if len(vertices) == 2*mask.bit_count() and sum(e <= vertices for e in edges) == mask.bit_count():
                masks.append(mask)
        covered = {0}
        for _ in range(d["k"]):
            covered |= {a | b for a in covered for b in masks}
        return (1 << len(edges))-1 in covered
    if kind == "progression":
        bound = sum(d["A"])
        return any(papers.check(kind, d, [a, b]) for a in range(bound+1)
                   for b in range(1, (bound-a)//(d["k"]-1)+1))
    domain = d["A"] if kind == "sumfree" else range(d["n"])
    return any(papers.check(kind, d, list(s)) for s in combinations(domain, d["k"]))


class PaperTests(unittest.TestCase):
    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake")
    @patch("experiments.runner.request")
    def test_parallel_comparison(self, request):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            request.return_value = {
                "finish": "stop", "model": "deepseek-flash", "content": '{"answer":null}',
                "usage": {"prompt_tokens": 1, "completion_tokens": 3, "total_tokens": 4},
            }
            args = ["--out", tmp, "--suite", "papers-dev", "--live", "--workers", "8"]
            runner.main(args + ["--max-calls", "5"])
            folder = next(Path(tmp).glob("live-*"))
            self.assertEqual(request.call_count, 5)
            with self.assertRaises(FileNotFoundError):
                compare.read(folder)
            runner.main(args + ["--max-calls", "144"])
            self.assertEqual(request.call_count, 144)
            self.assertIn("| adaptive | procedural | 0 | 0 |", compare.report(folder))
            path = folder / "0001.json"
            row = json.loads(path.read_bytes())
            row["status"] = "invalid"
            path.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "Grade mismatch"):
                compare.read(folder)

    def test_contrast_direction(self):
        a = {"x": {"status": "truncated"}, "y": {"status": "pass"}}
        b = {"x": {"status": "pass"}, "y": {"status": "wrong"}}
        self.assertEqual(compare.contrast(a, b), (["x"], ["y"]))

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake")
    @patch("experiments.runner.request")
    def test_budget_followup(self, request):
        def answer(finish):
            return {"finish": finish, "model": "deepseek-flash", "content": '{"answer":null}',
                    "usage": {"prompt_tokens": 1, "completion_tokens": 3, "total_tokens": 4}}

        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            args = ["--out", tmp, "--suite", "papers-dev", "--arms", "baseline",
                    "--live", "--max-calls", "36"]
            request.side_effect = [answer("length")]*2 + [answer("stop")]*34
            runner.main(args)
            base = next(Path(tmp).glob("live-*"))
            retry = args + ["--truncated-from", str(base), "--max-tokens", "8192"]
            with self.assertRaises(SystemExit):
                runner.main(retry + ["--thinking", "disabled"])
            request.side_effect = [answer("length"), answer("stop")]
            runner.main(retry)
            second, = set(Path(tmp).glob("live-*")) - {base}
            self.assertEqual(request.call_count, 38)
            self.assertIn("| 8192 | 2 |", calibration.budget_report([base, second]))
            with self.assertRaises(ValueError):
                calibration.ladder([base, base])
            request.side_effect = [answer("stop")]
            runner.main(retry + ["--truncated-from", str(second), "--max-tokens", "16384"])
            third, = set(Path(tmp).glob("live-*")) - {base, second}
            self.assertIn("| 16384 | 1 |", calibration.budget_report([base, second, third]))
            self.assertEqual(request.call_count, 39)

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake")
    @patch("experiments.runner.request")
    def test_regrade_calibration(self, request):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            request.return_value = {
                "finish": "length", "model": "deepseek-flash", "content": "",
                "usage": {"prompt_tokens": 1, "completion_tokens": 2048, "total_tokens": 2049,
                          "completion_tokens_details": {"reasoning_tokens": 2048}},
            }
            runner.main(["--out", tmp, "--suite", "papers-dev", "--arms", "baseline",
                         "--live", "--max-calls", "36"])
            folder = next(Path(tmp).glob("live-*"))
            text = calibration.report(folder)
            self.assertIn("0/18", text)
            self.assertIn("截断 36 次", text)
            path = folder / "0000.json"
            row = json.loads(path.read_bytes())
            row["status"] = "pass"
            path.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "recorded grade"):
                calibration.report(folder)
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                calibration.report(folder)

    def test_constant_null(self):
        rows = [{"case": key, "arm": "baseline", "repeat": 0,
                 "status": papers.grade(c, '{"answer":null}')} for key, c in papers.load().items()]
        counts = papers.paired_scores(rows)["baseline"]
        self.assertEqual(sum(s["complete"] for s in counts.values()), 24)
        self.assertFalse(any(s["both_pass"] for s in counts.values()))
        self.assertEqual(papers.paired_scores(rows[:1]), {})

    def test_bank(self):
        bank = papers.load()
        self.assertEqual(json.loads(json.dumps(build())), bank)
        self.assertEqual(Counter(c["split"] for c in bank.values()), {"dev": 36, "holdout": 12})
        self.assertEqual(set(Counter(c["pair"] for c in bank.values()).values()), {2})
        sources = [{c["source"] for c in bank.values() if c["split"] == split}
                   for split in ["dev", "holdout"]]
        self.assertTrue(sources[0].isdisjoint(sources[1]))
        for key, c in bank.items():
            with self.subTest(key=key):
                kind, data = c["family"], c["data"]
                answer = c["reference"]
                self.assertEqual(papers.grade(c, json.dumps({"answer": answer})), "pass")
                self.assertEqual(papers.grade(c, '{"answer":false}'), "invalid")
                self.assertEqual(papers.grade(c, '{"answer":null,"answer":null}'), "invalid")
                if kind == "permanent":
                    self.assertTrue(all(sum(r) == data["b"] for r in data["M"]))
                    self.assertEqual(papers.grade(c, json.dumps({"answer": answer+1})), "wrong")
                else:
                    self.assertEqual(possible(kind, data), answer is not None)
                if key.endswith("a"):
                    other = bank[key[:-1]+"b"]
                    if kind != "permanent":
                        self.assertNotEqual(answer is None, other["reference"] is None)
                    self.assertNotEqual(answer, other["reference"])
                    self.assertEqual(sum(v != other["data"][k] for k, v in data.items()), 1)

    def test_alternative_certificate(self):
        c = next(c for c in papers.load().values() if c["family"] == "strong" and c["reference"])
        other = [c["data"]["k"]+1-x for x in c["reference"]]
        self.assertEqual(papers.grade(c, json.dumps({"answer": other})), "pass")
        self.assertEqual(papers.grade(c, '{"answer":null}'), "wrong")

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake")
    @patch("experiments.runner.request")
    def test_isolation(self, request):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            args = ["--out", tmp, "--suite", "papers-holdout"]
            with self.assertRaises(SystemExit):
                runner.main(args + ["--live", "--max-calls", "1"])
            request.assert_not_called()
            self.assertEqual(runner.main(["--out", tmp, "--suite", "papers-dev"]), 0)
            jobs = json.loads(next(Path(tmp).glob("mock-*/manifest.json")).read_bytes())["jobs"]
            self.assertEqual(len(jobs), 144)
            for job in jobs:
                case = papers.load()[job["case"]]
                self.assertEqual(case["split"], "dev")
                prompt = json.dumps(job["payload"])
                for private in [case["source"], "reference", "holdout", job["case"]]:
                    self.assertNotIn(private, prompt)
            request.return_value = {"finish": "stop", "content": '{"answer":null}', "usage": {}}
            runner.main(["--out", tmp, "--suite", "papers-dev", "--live", "--max-calls", "1"])
            self.assertEqual(request.call_count, 1)
            row = json.loads(next(Path(tmp).glob("live-*/0000.json")).read_bytes())
            self.assertIn(row["status"], ["pass", "wrong", "invalid"])
