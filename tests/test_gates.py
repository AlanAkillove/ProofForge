import json
import shutil
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path

import yaml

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

    def test_unfinished_screen(self):
        path = self.project / "artifacts/falsification-report.yaml"
        original = yaml.safe_load(path.read_text())
        for change in ({"tests": []}, {"status": "draft"}, {"logical_status": "inconclusive"},
                       {"tests": [dict(original["tests"][0], result="inconclusive")]}):
            path.write_text(yaml.safe_dump(dict(original, **change)))
            _, state = invoke(STATE, self.project)
            self.assertEqual(state["next_skill"], "falsify-math-claim")
            self.assertEqual(state["pending"], ["falsification_report"])
            _, bundle = invoke(BUNDLE, self.project, "--inventory", "--license-file", ROOT / "LICENSE")
            self.assertFalse(bundle["ok"])

    def test_conditional_lemma_requires_review(self):
        path = self.project / "artifacts/lemma-certificate.yaml"
        path.write_text(path.read_text().replace('"proved"', '"conditional"'))
        _, state = invoke(STATE, self.project)
        self.assertEqual(state["next_skill"], "prove-proof-node")
        self.assertIn("lemma_certificate", state["pending"])

    def test_fidelity_before_proof(self):
        for name in ("lean-trace", "fidelity-audit"):
            (self.project / f"artifacts/{name}.yaml").unlink()
        self.assertEqual(invoke(STATE, self.project)[1]["next_skill"], "audit-formalization-fidelity")

    def test_audit_before_writing(self):
        (self.project / "manuscript.md").unlink(missing_ok=True)
        for name, skill in (("lean", "audit-lean-project"), ("fidelity", "audit-formalization-fidelity")):
            path = self.project / f"artifacts/{name}-audit.yaml"
            original = path.read_text()
            for verdict in ("conditional", "fail"):
                path.write_text(original.replace('verdict: "pass"', f'verdict: "{verdict}"'))
                self.assertEqual(invoke(STATE, self.project)[1]["next_skill"], skill)
            path.write_text(original)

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

    def test_inventory_is_not_approval(self):
        args = [self.project, "--license-file", ROOT / "LICENSE"]
        code, report = invoke(BUNDLE, *args, "--inventory")
        self.assertEqual((code, report["verdict"]), (0, "pass"))
        self.assertFalse(report["release_eligible"])
        code, report = invoke(BUNDLE, *args)
        self.assertEqual((code, report["verdict"]), (2, "conditional"))

    def test_counterexample_stops_routing(self):
        path = self.project / "artifacts/falsification-report.yaml"
        for old, new in [("screened-not-proved", "disproved"),
                         ("no-counterexample-found", "counterexample")]:
            original = path.read_text(encoding="utf-8")
            path.write_text(original.replace(old, new), encoding="utf-8")
            _, state = invoke(STATE, self.project)
            self.assertEqual(state["stage"], "BLOCKED")
            self.assertEqual(state["next_skill"], "falsify-math-claim")
            self.assertEqual(invoke(BUNDLE, self.project, "--inventory")[0], 1)
            path.write_text(original, encoding="utf-8")

    def test_conflicting_audits(self):
        path = self.project / "artifacts/release-audit.yaml"
        original = path.read_text(encoding="utf-8")
        for bad in [original + "\nverdict: pass\n", original.replace('result: "pass"', 'result: "fail"'),
                    original.replace('project_id: "even-square"', 'project_id: "other"')]:
            path.write_text(bad, encoding="utf-8")
            self.assertEqual(invoke(BUNDLE, self.project)[0], 1)
        path.write_text(original, encoding="utf-8")
        (self.project / "release-audit.yaml").write_text("verdict: pass")
        self.assertEqual(invoke(BUNDLE, self.project)[0], 1)

    def test_no_checks_is_not_success(self):
        folder = self.project / "empty"
        folder.mkdir()
        self.assertEqual(invoke("scripts/validate_skills.py", folder)[0], 1)
        (folder / "unknown.json").write_text('{"artifact_type":"unrecognized"}')
        self.assertEqual(invoke(VALIDATE, folder, "--allow-unknown")[0], 1)

    def test_duplicate_artifact_in_one_project(self):
        folder = self.project / "duplicates"
        folder.mkdir()
        for name in ["one.yaml", "two.yaml"]:
            shutil.copyfile(self.project / "artifacts/proof-dag.yaml", folder / name)
        code, report = invoke(VALIDATE, folder)
        self.assertEqual(code, 1)
        self.assertEqual(report["errors"][0]["error"], "duplicate artifact id")
