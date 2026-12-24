import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from experiments import compare, review, runner, skill_profiles
from test_gates import ROOT, invoke


class CandidateTests(unittest.TestCase):
    def test_manifest_and_resources(self):
        data = json.loads((ROOT / ".codex-plugin/plugin.json").read_bytes())
        directory = ROOT / data["skills"]
        names = {p.parent.name for p in directory.glob("*/SKILL.md")}
        self.assertEqual(len(names), 7)
        for path in directory.rglob("*.md"):
            body = path.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)]+)\)", body):
                target = (path.parent / link).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), target)
            for command in re.findall(r"python ([\w./-]+\.py)", body):
                self.assertTrue((ROOT / command).is_file(), command)
            for name in re.findall(r"\$([a-z-]+)", body):
                self.assertIn(name, names)

    def test_status_and_legacy(self):
        project = ROOT / "examples/even-square"
        _, state = invoke("scripts/project_status.py", project)
        _, old = invoke("skills/ai4math-orchestrate/scripts/check_project_state.py", project)
        self.assertEqual(old["next_skill"], "audit-math-release")
        self.assertEqual(state["next_skill"], "review-research")
        self.assertEqual(state["task"], "release")
        self.assertFalse(state["release_eligible"])
        with tempfile.TemporaryDirectory() as tmp:
            _, state = invoke("scripts/project_status.py", tmp)
            self.assertEqual(state["next_skill"], "define-problem")

    def test_ablation(self):
        for case in review.BANK.values():
            texts = {arm: skill_profiles.render(case, arm) for arm in skill_profiles.ARMS}
            self.assertEqual(len(set(texts.values())), 4)
            full = texts["v2"]
            self.assertTrue(full.startswith(texts["v2-core"]))
            self.assertEqual(re.sub(r"## Methods\n.*?(?=## Evidence\n)", "", full, flags=re.S),
                             texts["v2-no-methods"])
            for arm in skill_profiles.COMPARISON:
                self.assertEqual(skill_profiles.messages(case, arm)[1]["content"], case["question"])

    @patch.dict(os.environ, DEEPSEEK_API_KEY="fake")
    @patch("experiments.runner.request")
    def test_full_comparison_offline(self, request):
        request.return_value = dict(content='{"answer":{"first":0,"reason":"ok","check":0}}',
                                    model="deepseek-flash", finish="stop",
                                    usage=dict(prompt_tokens=10, completion_tokens=20, total_tokens=30))
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            args = ["--suite", "skills-dev", "--out", tmp]
            runner.main(args)
            request.assert_not_called()
            runner.main(args + ["--live", "--max-calls", "120"])
            folder = next(Path(tmp).glob("live-*"))
            self.assertEqual(request.call_count, 120)
            report = compare.audit_report(folder, skills=True)
            self.assertIn("| v2-no-methods | v2 | 0 | 0 | +0.0 | +0 |", report)
            self.assertIn("| Lean 语义 | 0/4 |", report)
            self.assertIn("| 仅原因标签不符（全题库） | 0 | 0 | 0 | 0 | 0 |", report)
            self.assertEqual(json.loads((folder / "summary.json").read_bytes())["vs_v2"]["v1"]["paired"], 24)
