import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = "skills/ai4math-orchestrate/scripts/check_project_state.py"
BUNDLE = "skills/audit-math-release/scripts/check_release_bundle.py"
VALIDATE = "scripts/validate_artifacts.py"


def invoke(script, *args):
    p = subprocess.run([sys.executable, ROOT / script, *args], capture_output=True,
                       text=True, cwd=ROOT.parent, timeout=20)
    if not p.stdout:
        raise AssertionError(p.stderr)
    return p.returncode, json.loads(p.stdout)


class GateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "case"
        shutil.copytree(ROOT / "examples/even-square", self.project)

    def test_failed_review_blocks_routing(self):
        audit = self.project / "artifacts/release-audit.yaml"
        audit.write_text('verdict: fail\n')
        code, bundle = invoke(BUNDLE, self.project)
        _, state = invoke(STATE, self.project)
        self.assertEqual(code, 1)
        self.assertEqual(bundle["release_status"], "FAIL")
        self.assertEqual(state["release_status"], "FAIL")
        self.assertNotEqual(state["stage"], "RELEASE_CANDIDATE")

    def test_parent_cannot_supply_license(self):
        (self.project.parent / "LICENSE").write_text("parent")
        code, report = invoke(BUNDLE, self.project)
        self.assertIn("license", report["missing_required"])
        self.assertEqual(code, 2)

    def test_bad_inputs(self):
        bad = self.project / "bad.json"
        bad.write_text('{"artifact_type":[]}')
        for path in (bad, self.project / "absent"):
            code, result = invoke(VALIDATE, path)
            self.assertEqual(code, 1)
            self.assertTrue(result["errors"])
