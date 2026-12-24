import json
import re
import subprocess
import sys
import unittest

import jsonschema
import yaml

from test_gates import ROOT, invoke

SKILLS = ROOT / "skills"
EXAMPLE = ROOT / "examples/even-square/artifacts"


class SkillTests(unittest.TestCase):
    def test_local_links(self):
        for path in SKILLS.glob("*/SKILL.md"):
            body = path.read_text(encoding="utf-8")
            for link in re.findall(r"(?:references|scripts)/[\w.-]+\.(?:md|yaml|py)", body):
                self.assertTrue((path.parent / link).is_file() or (ROOT / link).is_file(), link)
            for name in re.findall(r"\$([a-z]+(?:-[a-z]+)+)", body):
                self.assertTrue((SKILLS / name / "SKILL.md").is_file(), name)

    def test_templates_with_sample_inputs(self):
        # Synthetic values exercise field types only. Never write an approval to disk.
        samples = {
            "result": "not-run", "verdict": "conditional", "class": "minimal",
            "logical_status": "inconclusive", "proof_status": "blocked",
            "outcome": "conditional", "kind": "prove",
        }

        def fill(data):
            if isinstance(data, list):
                for item in data:
                    fill(item)
            elif isinstance(data, dict):
                for key, value in data.items():
                    if key in samples and isinstance(value, str) and "|" in value:
                        choices = value.split("|")
                        data[key] = samples[key] if samples[key] in choices else choices[-1]
                    else:
                        fill(value)

        paths = list(SKILLS.glob("*/references/*-template.yaml"))
        self.assertEqual(len(paths), 11)
        for path in paths:
            with self.subTest(template=path.name):
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                fill(data)
                if data["artifact_type"] == "problem-contract":
                    self.assertIs(data["human_approval"]["approved"], False)
                    data["human_approval"].update(approved=True, approved_version="test")
                if data["artifact_type"] == "proof-dag":
                    data["nodes"][0]["statement"] = "0 = 0"
                self.validate(data)

    def validate(self, data):
        schema = ROOT / "schemas" / (data["artifact_type"] + ".schema.json")
        jsonschema.Draft202012Validator(json.loads(schema.read_text())).validate(data)

    def test_draft_generators(self):
        for script, args, key, expected in [
            ("falsify-math-claim/scripts/new_falsification_report.py",
             [EXAMPLE / "problem-contract.yaml"], "logical_status", "inconclusive"),
            ("prove-proof-node/scripts/new_lemma_certificate.py",
             [EXAMPLE / "proof-dag.yaml", "L1"], "outcome", "conditional"),
        ]:
            output = subprocess.check_output(
                [sys.executable, SKILLS / script, *args, "--project-id", "even-square"], timeout=20)
            data = yaml.safe_load(output)
            self.validate(data)
            self.assertEqual((data["status"], data[key]), ("draft", expected))

    def test_score_order(self):
        code, report = invoke(SKILLS / "select-proof-strategy/scripts/score_routes.py",
                              EXAMPLE / "route-portfolio.yaml")
        self.assertEqual(code, 0)
        scores = [entry["score"] for entry in report["ranked_routes"]]
        self.assertTrue(scores)
        self.assertEqual(scores, sorted(scores, reverse=True))
