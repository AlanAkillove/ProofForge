import unittest
from copy import deepcopy
import sys
import json
import tempfile
from pathlib import Path

from test_gates import ROOT, invoke

CLI = "skills/build-proof-dag/scripts/validate_proof_dag.py"
sys.path.insert(0, str((ROOT / CLI).parent))
from impact import affected_nodes
sys.path.pop(0)


class ImpactTests(unittest.TestCase):
    def check(self, graph, changed, expected):
        before = deepcopy((graph, changed))
        actual = affected_nodes(graph, changed)
        self.assertIsInstance(actual, set)
        self.assertEqual(actual, expected)
        self.assertEqual((graph, changed), before, "inputs mutated")

    def test_ramsey(self):
        g = {"L1": [], "L2": [], "C1": [], "T0": ["L1", "L2", "C1"]}
        self.check(g, {"C1"}, {"C1", "T0"})

    def test_direction(self):
        self.check({"A": [], "B": ["A"]}, {"B"}, {"B"})

    def test_chain(self):
        self.check({"C": ["B"], "B": ["A"], "A": []}, {"A"}, {"A", "B", "C"})

    def test_diamond(self):
        g = {"D": ["B", "C"], "B": ["A"], "C": ["A"], "A": [], "E": []}
        self.check(g, {"A"}, {"A", "B", "C", "D"})
        self.check(g, {"C"}, {"C", "D"})

    def test_many(self):
        g = {"A": [], "B": [], "C": ["A", "B"], "D": [], "E": ["D"]}
        self.check(g, {"A", "D"}, {"A", "C", "D", "E"})

    def test_empty(self):
        self.check({}, set(), set())
        self.check({"X": []}, set(), set())
        self.check({"X": []}, {"X"}, {"X"})

    def test_long(self):
        graph = {str(i): [str(i - 1)] for i in range(1, 3000)}
        graph["0"] = []
        self.check(graph, {"0"}, set(graph))


class ImpactCLI(unittest.TestCase):
    def test_multiple_changes(self):
        dag = ROOT / "examples/ramsey-r33/artifacts/proof-dag.yaml"
        code, report = invoke(CLI, dag, "--changed", "C1", "--changed", "L1")
        self.assertEqual(code, 0)
        self.assertEqual(report["affected_nodes"], ["L1", "C1", "T0"])
        self.assertTrue(report["root_affected"])

    def test_long_chain_and_invalid_graphs(self):
        nodes = [dict(id=str(i), statement="x", status="candidate",
                      depends_on=[str(i-1)] if i else []) for i in range(3000)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dag.json"
            def check(change):
                path.write_text(json.dumps(dict(artifact_type="proof-dag", root="2999", nodes=nodes)))
                return invoke(CLI, path, "--changed", change)
            code, report = check("0")
            self.assertEqual(code, 0)
            self.assertEqual(len(report["affected_nodes"]), 3000)
            for change, deps in [("absent", []), ("0", ["2999"]), ("0", ["missing"])]:
                nodes[0]["depends_on"] = deps
                code, report = check(change)
                self.assertEqual(code, 1)
                self.assertNotIn("affected_nodes", report)
