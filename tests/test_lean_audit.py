"""Offline parser tests plus explicitly enabled tests against a real toolchain."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_gates import ROOT, invoke

sys.path.insert(0, str(ROOT / "scripts"))
import audit_lean as lean
sys.path.pop(0)


class LeanAuditTests(unittest.TestCase):
    def test_policy(self):
        cases = [
            ("'x' does not depend on any axioms", "PASS"),
            ("'x' depends on axioms: [Classical.choice, Quot.sound, propext]", "PASS"),
            ("'x' depends on axioms: [propext, sorryAx]", "FAIL"),
            ("'x' depends on axioms: [unsafeClaim]", "FAIL"),
            ("'not_x' depends on axioms: [propext]", "UNKNOWN"),
            ("'x' depends on axioms: [propext", "UNKNOWN"),
            ("'x' does not depend on any axioms\n'x' depends on axioms: [magic]", "UNKNOWN"),
        ]
        for output, status in cases:
            with self.subTest(output=output):
                self.assertEqual(lean.inspect_axioms(output, "x")["status"], status)

    def test_missing_lake(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, result = invoke("scripts/audit_lean.py", "--bin-dir", tmp)
        self.assertEqual((code, result["status"]), (2, "UNKNOWN"))
        self.assertFalse(result["release_eligible"])

    def test_source_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            good = lean.prepare(folder, "even-square")
            bad = lean.prepare(folder, "lean-bad")
            for name in ("Audit.lean", "Statements.lean"):
                self.assertNotEqual(good["sha256"][name], bad["sha256"][name])

    def test_wrong_version_and_timeout(self):
        with patch.object(lean.shutil, "which", return_value="lake"), patch.object(
                lean.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "Lean (version 4.31.0, test)"
            report, code = lean.audit("even-square")
            self.assertEqual((code, report["reason"]), (2, "VERSION_MISMATCH"))
            run.side_effect = lean.subprocess.TimeoutExpired("lake", 1)
            report, code = lean.audit("even-square")
            self.assertEqual((code, report["status"]), (3, "ERROR"))


@unittest.skipUnless(os.getenv("PROOFFORGE_TEST_LEAN") == "1", "requires Lean 4.32.0")
class LeanLiveTests(unittest.TestCase):
    def run_fixture(self, fixture):
        p = lean.subprocess.run([sys.executable, ROOT / "scripts/audit_lean.py",
                                 "--fixture", fixture], capture_output=True, text=True, timeout=510)
        self.assertTrue(p.stdout, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual([s["exit_code"] for s in result["steps"]], [0]*4, result)
        self.assertFalse(result["release_eligible"])
        return p.returncode, result

    def test_even_square(self):
        code, report = self.run_fixture("even-square")
        self.assertEqual((code, report["status"]), (0, "PASS"))
        self.assertEqual(report["declarations"]["even_square"]["axioms"], ["propext"])

    def test_rejected_axioms(self):
        code, report = self.run_fixture("lean-bad")
        self.assertEqual((code, report["status"]), (1, "FAIL"))
        checks = report["declarations"]
        self.assertEqual(checks["bad_release_theorem"]["rejected"], ["sorryAx"])
        self.assertEqual(checks["suspicious_theorem"]["rejected"], ["magic"])

    def test_wrong_statement(self):
        with patch.dict(lean.TARGETS, {"even-square": {"even_square": "True"}}):
            result, code = lean.audit("even-square")
        self.assertEqual((code, result["reason"]), (1, "DECLARATION_FAILED"))
        self.assertEqual(result["steps"][-2]["exit_code"], 0)
