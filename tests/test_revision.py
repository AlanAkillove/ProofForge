import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import sys

from test_gates import ROOT, invoke

sys.path.insert(0, str(ROOT / "scripts"))
import review_claim
from review_revision import compare
sys.path.pop(0)


class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "baseline"
        self.project = Path(tmp.name) / "提交 v2"
        for folder in (self.base, self.project):
            shutil.copytree(ROOT / "demo/revisions/base", folder)

    def edit(self, folder, change):
        path = folder / "proof-dag.json"
        doc = json.loads(path.read_text())
        change(doc)
        path.write_text(json.dumps(doc))

    def test_restore_evidence(self):
        path = self.project / "enumeration.txt"
        original = path.read_bytes()
        path.write_bytes(b"new")
        result, code = compare(self.base, self.project, True)
        self.assertEqual(code, 1)
        self.assertEqual(result["impact_path"], ["C1", "T0"])
        self.assertEqual(result["claim_review"]["math_status"], "PASS")
        path.write_bytes(original)
        result, code = compare(self.base, self.project, True)
        self.assertEqual((code, result["affected_nodes"]), (0, []))
        self.assertFalse(result["release_eligible"])

    def test_renamed_reordered_chain(self):
        def reshape(doc):
            by_id = {row["id"]: row for row in doc["nodes"]}
            by_id["L2"]["depends_on"] = ["leaf"]
            by_id["L1"]["id"] = "leaf"
            by_id["T0"]["depends_on"] = ["L2", "C1"]
            doc["nodes"].reverse()
        for folder in (self.base, self.project):
            self.edit(folder, reshape)
        self.edit(self.project, lambda doc: doc["nodes"][-1].update(statement="Changed"))
        code, report = invoke("scripts/review_revision.py", "--baseline", self.base,
                              "--project", self.project, "--recompute")
        self.assertEqual(code, 2)
        self.assertEqual(report["impact_path"], ["leaf", "L2", "T0"])
        self.assertEqual(set(report["affected_nodes"]), {"leaf", "L2", "T0"})

    def test_invalid_dag(self):
        self.edit(self.project, lambda doc: doc["nodes"][0].update(depends_on=["T0"]))
        with self.assertRaisesRegex(ValueError, "INVALID_GRAPH"):
            compare(self.base, self.project)

    def test_duplicate_id(self):
        self.edit(self.project, lambda doc: doc["nodes"].append(doc["nodes"][0]))
        with self.assertRaisesRegex(ValueError, "INVALID_GRAPH"):
            compare(self.base, self.project)

    def test_claim_project_mismatch(self):
        self.edit(self.project, lambda doc: doc.update(project_id="another"))
        with self.assertRaisesRegex(ValueError, "CLAIM_GRAPH_MISMATCH"):
            compare(self.base, self.project)

    def test_truncated_search(self):
        with patch.object(review_claim, "count_k6", return_value=({2: 100}, None)):
            result, code = compare(self.base, self.project, True)
        self.assertEqual(code, 2)
        self.assertEqual(result["claim_review"]["coverage"], "INSUFFICIENT")

    def test_absent_target(self):
        result, code = review_claim.review(self.project, self.base / "absent", "T0", True)
        self.assertEqual((code, result["math_status"]), (2, "UNKNOWN"))
