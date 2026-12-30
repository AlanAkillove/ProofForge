import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from test_gates import ROOT, invoke

CLI = "scripts/review_claim.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name) / "target.json"
        self.project = Path(tmp.name) / "提交"
        self.project.mkdir()
        self.claim = self.project / "claim.json"
        self.base = json.loads((ROOT / "demo/targets/k6-1.json").read_text())
        self.target.write_text(json.dumps(self.base))

    def check(self, doc, expected):
        self.claim.write_text(json.dumps(doc))
        code, result = invoke(CLI, "--target", self.target, "--project", self.project,
                              "--node", "T0", "--recompute")
        self.assertEqual(code, expected, result)
        self.assertFalse(result["release_eligible"])
        return result

    def test_replay(self):
        for k in (1, 2, 3):
            doc = json.loads((ROOT / f"demo/targets/k6-{k}.json").read_text())
            self.target.write_text(json.dumps(doc))
            r = self.check(doc, 1 if k == 3 else 0)
            self.assertEqual(r["computation"]["checked"], 32768)
            self.assertEqual(r["computation"]["below_threshold"], 1760 if k == 3 else 0)
            self.assertEqual(r["math_status"], "FAIL" if k == 3 else "PASS")
            if k == 3:
                self.assertEqual(len(r["candidate_witness"]), 15)
                self.assertEqual(r["witness_status"], "PASS")
                self.assertEqual(r["release_status"], "FAIL")

    def test_target_changes(self):
        self.assertEqual(self.check(dict(self.base, statement="Edited"), 2)["target_match"],
                         "UNCONFIRMED")
        self.assertEqual(self.check(dict(self.base, required=[]), 1)["target_match"], "MISMATCH")
        self.base["goal"]["min_count"] = True
        self.assertIn("INVALID_PARAMETER", self.check(self.base, 1)["findings"])

    def test_evidence(self):
        path = self.project / "old.txt"
        path.write_bytes(b"original")
        self.base["evidence"] = dict(path="old.txt", sha256=hashlib.sha256(b"original").hexdigest())
        self.target.write_text(json.dumps(self.base))
        for k in (2, 3):
            self.base["goal"]["min_count"] = k
            self.assertEqual(self.check(self.base, 1)["coverage"], "INSUFFICIENT")
        path.write_bytes(b"changed")
        self.assertEqual(self.check(self.base, 1)["coverage"], "STALE")
        self.base["evidence"]["path"] = "../target.json"
        self.assertIn("EVIDENCE_BINDING_MISMATCH", self.check(self.base, 1)["findings"])

    def test_reject_external_and_executable_fields(self):
        for name in ("../target.json", "C:/outside", "/outside", "absent"):
            doc = dict(self.base, evidence=dict(path=name, sha256="unknown"))
            self.assertEqual(self.check(doc, 1)["math_status"], "UNKNOWN")
        self.check(dict(self.base, command="unused"), 1)
