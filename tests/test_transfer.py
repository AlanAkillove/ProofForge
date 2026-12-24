import json
import os
import unittest
from itertools import combinations

from experiments import transfer as t
from experiments.transfer_run import select
from experiments.review import summarize


def answer(value):
    return {"content":json.dumps({"answer":value}), "finish":"stop"}


class TransferTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(t.catalog()),7)
        self.assertEqual(len(t.CASES),20)
        for case in t.CASES.values():
            self.assertIn(case["skill"],t.catalog())
            self.assertEqual(t.task_prompt(case,"none")[1],t.task_prompt(case,case["skill"])[1])
        self.assertEqual(select(answer("../x")), "invalid")
        with self.assertRaises(ValueError):
            t.task_prompt(t.CASES["L1"], "../x")

    def test_dag(self):
        for idx,seeds in enumerate([["B"],["A","C"],["D"],["L","X"]],1):
            affected=set(seeds)
            for _ in t.graph:
                affected.update(k for k,v in t.graph.items() if affected.intersection(v))
            key=f"D{idx}"
            self.assertEqual(t.grade(key,answer(sorted(affected,reverse=True))),"pass")
            self.assertEqual(t.grade(key,answer(sorted(affected)+seeds)),"wrong")

    def test_witness(self):
        for i in range(1,5):
            key=f"C{i}"
            n,edges,k=t.CASES[key]["gold"]
            solutions=[s for s in combinations(range(n),k) if not any(set(edge)<=set(s) for edge in edges)]
            self.assertEqual(t.grade(key,answer(None)), "wrong" if solutions else "pass")
            for s in solutions:
                self.assertEqual(t.grade(key,answer(s)),"pass")
            self.assertEqual(t.grade(key,answer([0]*k)),"wrong")
        self.assertEqual(t.grade("Q1",answer(["AEA",0])),"wrong")

    def test_reason_only(self):
        row=dict(case="union-extremal-b",arm="baseline",repeat=0,status="wrong",
                 parts=dict(first=True,reason=False,check=True),**answer({"first":4}))
        stats=summarize([row])["baseline"]
        self.assertEqual(stats["location_and_check"],1)
        self.assertEqual(stats["reason_only_mismatch"],1)
        self.assertEqual(stats["accepted_flawed"],0)

    @unittest.skipUnless(os.getenv("PROOFFORGE_TEST_LEAN")=="1","optional Lean check")
    def test_semantics(self):
        self.assertEqual(t.grade("F1",answer("∀ x, ∃ y, R x y")),"pass")
        self.assertEqual(t.grade("F1",answer(t.CASES["F2"]["gold"])),"meaning")
        self.assertEqual(t.grade("F1",answer("True\n#eval 1")),"invalid")
