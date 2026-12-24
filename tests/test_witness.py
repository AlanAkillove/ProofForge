import json
from pathlib import Path
import unittest
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from witness import validate_witness
import review_claim
sys.path.pop(0)


def sample():
    return json.loads(Path(__file__).with_name("candidate.json").read_text(encoding="utf8"))


class WitnessTests(unittest.TestCase):
    def test_threshold(self):
        for k, expected in [(1, False), (2, False), (3, True)]:
            self.assertIs(validate_witness(6, k, sample()), expected)

    def test_symmetry(self):
        data = sample()[::-1]
        for row in data:
            row["edge"] = [5 - v for v in row["edge"]]
            row["color"] = 1 - row["color"]
        self.assertIs(validate_witness(6, 3, data), True)

    def test_all_red(self):
        data = sample()
        for row in data:
            row["color"] = 0
        self.assertIs(validate_witness(6, 3, data), False)

    def test_graph_shape(self):
        data = sample()
        self.assertIs(validate_witness(6, 3, data[:-1]), False)
        data[-1] = dict(data[0], edge=data[0]["edge"][::-1])
        self.assertIs(validate_witness(6, 3, data), False)

    def test_bad_rows(self):
        for change in ({"edge": [0, 0]}, {"edge": [-1, 2]}, {"edge": [0, 6]},
                       {"edge": [False, 1]}, {"edge": [0]}, {"edge": None},
                       {"color": True}, {"color": 2}, {"color": "1"}):
            with self.subTest(change=change):
                data = sample()
                data[0].update(change)
                self.assertIs(validate_witness(6, 3, data), False)

    def test_invalid_inputs(self):
        for data in (None, {}, [None] * 15, [{}] * 15):
            self.assertIs(validate_witness(6, 3, data), False)
        for n, k in ((5, 3), (6, 4), (6.0, 3), (6, 3.0)):
            self.assertIs(validate_witness(n, k, sample()), False)

    def test_malformed_tail_and_alias(self):
        data = sample()
        for row in ({}, data[0], dict(data[2], color=True)):
            self.assertFalse(validate_witness(6, 3, data[:-1] + [row]))
        data[2]["color"] = True
        self.assertFalse(validate_witness(6, 3, data))

    def test_invalid_search_result_stays_unknown(self):
        with patch.object(review_claim, "count_k6", return_value=({2: 1760, 3: 31008}, sample()[:-1])):
            report, code = review_claim.review(ROOT / "demo/submissions/k6-3",
                                               ROOT / "demo/targets/k6-3.json", "T0", True)
        self.assertEqual(code, 2)
        self.assertEqual(report["math_status"], "UNKNOWN")
        self.assertEqual(report["witness_status"], "FAIL")
        self.assertFalse(report["release_eligible"])
