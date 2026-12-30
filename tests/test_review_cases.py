import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from itertools import combinations, permutations, product
from pathlib import Path
from unittest.mock import patch

from experiments import compare, review, runner


def greedy(lists, order, used=frozenset()):
    if not order:
        return True
    choices = lists[order[0]] - used
    return bool(choices) and all(greedy(lists, order[1:], used | {v}) for v in choices)


class ReviewTests(unittest.TestCase):
    def checks(self, name, a, b=None):
        for suffix, n in zip("ab", (a, a if b is None else b)):
            self.assertEqual(review.BANK[f"{name}-{suffix}"]["gold"]["check"], n)

    def test_lists(self):
        monitors = [{1,2,4}, {1,2,5}, {1,3,6}, {2,3,6}]
        hits = [sum({x,y} <= m for m in monitors) for x,y in product(range(1,4), range(4,7))]
        self.assertEqual(sum(hits), 8)
        self.checks("lists-cover", hits.count(0))
        self.checks("lists-greedy", sum(greedy([{1},{1,2},{1,2,3}], p)
                                        for p in permutations(range(3))))
        rep, other = {1,2,3}-{1,4}, {1,2,4}-{1,4}
        self.checks("lists-extension", sum(not other-{v} for v in rep),
                    sum(not rep-{v} for v in other))
        self.assertTrue(greedy([rep, other, {2,3,5}], [1,0,2]))

    def test_bounds(self):
        subsets = [set(c) for k in range(8) for c in combinations(range(1,8), k)]
        for suffix in "ab":
            question = review.BANK["union-boundary-" + suffix]["question"]
            members = re.search(r"F consist of all subsets of \{([0-9,]+)\}", question)
            base = set(map(int, members[1].split(",")))
            size = int(re.search(r"F has (\d+) members", question)[1])
            self.assertEqual(2**len(base), size)
            self.assertEqual(base, {1, 2, 3, 4})
        family = [s for s in subsets if s <= {1,2,3,4}]
        self.assertEqual(len(family), sum(len(s)<=2 and 6 not in s and 7 not in s for s in subsets))
        self.checks("union-boundary", sum(len(s)>2 for s in family))
        self.checks("union-extremal", sum(all(len(t|s)<=4 for t in family)
                                         for s in subsets if s not in family))
        distances = [(len(x^y), len(x|y)) for x,y in combinations(
            [{1,2,3}, {1,2,4}, {1,3,5}, {2,4,5}], 2)]
        self.assertTrue(all(d <= 4 for d, _ in distances))
        self.checks("union-distance", sum(u>4 for _, u in distances))

    def test_field_and_quantifiers(self):
        for q in (2, 3):
            matrices = list(product(range(q), repeat=4))
            nonzero = sum((a**q-a) % q != 0 for a,b,c,d in matrices)
            self.assertEqual(nonzero, 0)
            if q == 2:
                self.assertEqual(sum((a*d-b*c)%q for a,b,c,d in matrices), 6)
                self.checks("matrix-degree", nonzero)
            else:
                self.checks("matrix-function", sum(c % q != 0 for c in [0,-1,0,1]))
        singletons = [{i} for i in range(3)]
        self.checks("lean-conclusion", sum(bool(x and y) for x,y in product(singletons, repeat=2)),
                    sum(bool(x & y) for x,y in product(singletons, repeat=2)))
        sets = [{0,1,2}-{i} for i in range(3)]
        self.checks("lean-premise", int(all(x & y for x,y in product(sets, repeat=2))),
                    int(bool(set.intersection(*sets))))

    def test_revision(self):
        for target, old, graph in [("lists", "P", {"C":"P", "E":"", "N":""}),
                                   ("matrix", "A", {"B":"A", "C":"", "D":"BC", "E":"C"})]:
            stale = {old}
            for _ in range(len(graph)):
                stale |= {k for k, deps in graph.items() if stale.intersection(deps)}
            self.checks("revision-"+target, len(stale))

    def test_pairs_and_grading(self):
        self.assertEqual(len(review.BANK), 24)
        for key, case in review.BANK.items():
            gold = case["gold"]
            other = review.BANK[key[:-1]+("a" if key.endswith("b") else "b")]
            self.assertNotEqual(gold["first"] == 0, other["gold"]["first"] == 0)
            self.assertEqual(gold["first"] == 0, gold["reason"] == "ok")
            for field in gold:
                changed = dict(gold)
                changed[field] = (gold[field]+1 if field != "reason"
                                  else "choice" if gold[field] == "ok" else "ok")
                status, parts = review.evaluate(case, json.dumps({"answer": changed}))
                self.assertEqual((status, sum(parts.values())), ("wrong", 2))
            self.assertEqual(review.evaluate(case, json.dumps({"answer": gold}))[0], "pass")
            self.assertEqual(review.evaluate(case, json.dumps({"answer": dict(gold, first=False)}))[0], "invalid")
            self.assertNotIn(key, str(review.messages(case, "adaptive")))

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake")
    @patch("experiments.runner.request")
    def test_accept_all(self, request):
        request.return_value = dict(content='{"answer":{"first":0,"reason":"ok","check":0}}',
                                    finish="stop", model="deepseek-flash",
                                    usage=dict(prompt_tokens=10, completion_tokens=20, total_tokens=30))
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            runner.main(["--suite","review-dev","--out",tmp,"--live","--max-calls","96"])
            report = json.loads(next(Path(tmp).glob("live-*/summary.json")).read_bytes())
            folder = next(Path(tmp).glob("live-*"))
            self.assertIn("12/12 | 0/12", compare.audit_report(folder))
            path = folder / "0000.json"
            row = json.loads(path.read_bytes())
            row["parts"]["first"] = not row["parts"]["first"]
            path.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "Partial grade mismatch"):
                compare.read(folder, audit=True)
            for stats in report["audit"].values():
                self.assertEqual(stats["accepted_flawed"], 12)
                self.assertEqual(stats["both_pass"], 0)
                self.assertEqual(stats["complete_pairs"], 12)

    @unittest.skipUnless(os.getenv("PROOFFORGE_TEST_LEAN") == "1", "optional Lean check")
    def test_lean(self):
        output = subprocess.check_output(["lean", review.LEAN], text=True, timeout=60)
        self.assertEqual(output.count("does not depend on any axioms"), 4)
