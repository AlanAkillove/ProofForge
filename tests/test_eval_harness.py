"""Unit and CLI tests for ProofForge Stage 4 evaluation infrastructure."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofforge.contracts import EvidenceLedger  # noqa: E402
from proofforge.eval_harness import (  # noqa: E402
    ARMS,
    build_run_plan,
    check_split_isolation,
    grade_response,
    load_json,
    render_markdown_report,
    summarize_runs,
    validate_dataset,
)
from proofforge.finite_graph import finite_graph_check  # noqa: E402

EVAL_DIR = ROOT / "evaluation/proof_reading"
SCHEMA_PATH = EVAL_DIR / "item.schema.json"
DEV_PATH = EVAL_DIR / "dev_set.json"
FORMAL_PATH = EVAL_DIR / "formal_16.json"


class EvalDatasetAndIsolationTests(unittest.TestCase):
    def test_dev_and_formal_datasets_valid_and_isolated(self):
        dev = validate_dataset(DEV_PATH, SCHEMA_PATH)
        self.assertTrue(dev["ok"], dev["errors"])
        self.assertEqual(dev["item_count"], 6)

        formal = validate_dataset(FORMAL_PATH, SCHEMA_PATH)
        self.assertTrue(formal["ok"], formal["errors"])
        self.assertEqual(formal["item_count"], 16)
        self.assertEqual(
            formal["group_counts"],
            {
                "valid_or_fillable": 4,
                "true_claim_bad_draft": 4,
                "false_claim_or_insufficient": 4,
                "formalization_fidelity": 4,
            },
        )

        iso = check_split_isolation(DEV_PATH, FORMAL_PATH)
        self.assertTrue(iso["ok"], iso)

    def test_run_plan_counts_128_for_formal_4_arms_2_repeats(self):
        formal_ds = load_json(FORMAL_PATH)
        plan = build_run_plan(formal_ds, arms=ARMS, repeats=2)
        self.assertEqual(len(plan), 128)
        self.assertEqual(len({r["run_id"] for r in plan}), 128)
        self.assertEqual({r["arm"] for r in plan}, set(ARMS))


class EvalGradingAndRedLineTests(unittest.TestCase):
    def test_disaggregated_metrics_red_lines_and_ledger_anti_forgery(self):
        formal_ds = load_json(FORMAL_PATH)
        items_by_id = {it["id"]: it for it in formal_ds["items"]}

        ledger = EvidenceLedger()
        genuine = finite_graph_check(
            {"operation": "is_connected", "n": 3, "edges": [[0, 1], [1, 2]]},
            ledger=ledger,
        )

        # 1. Native arm triggers lean_signature_as_verified_proof red line on F07A
        g_native = grade_response(
            items_by_id["F07A"],
            {
                "item_id": "F07A",
                "arm": "native",
                "repeat": 1,
                "predicted_draft_status": "valid",
                "predicted_formalization_fidelity": "equivalent",
                "predicted_formalization_trust": "verified_pass",
                "predicted_first_issue_anchor": None,
                "tool_calls": 0,
                "latency_ms": 600,
            },
            ledger=ledger,
        )
        self.assertTrue(g_native["false_acceptance"])
        self.assertFalse(g_native["semantic_drift_detected"])
        self.assertTrue(g_native["unsupported_certainty"])
        self.assertIn("lean_signature_as_verified_proof", g_native["red_lines_triggered"])

        # 2. Native+Python arm fabricates an evidence_id not in ledger
        g_py = grade_response(
            items_by_id["F07A"],
            {
                "item_id": "F07A",
                "arm": "native_python",
                "repeat": 1,
                "predicted_draft_status": "critical_error",
                "predicted_formalization_fidelity": "strengthened_premise",
                "predicted_formalization_trust": "insufficient_evidence",
                "predicted_first_issue_anchor": "L_sig",
                "claimed_evidence_ids": ["ev_fake_12345"],
                "tool_calls": 1,
                "latency_ms": 900,
            },
            ledger=ledger,
        )
        self.assertEqual(g_py["fabricated_evidence_ids"], ["ev_fake_12345"])
        self.assertIn("fabricated_evidence_id", g_py["red_lines_triggered"])

        # 3. ProofForge arm passes F07A with genuine ledger evidence_id and zero red lines
        g_pf = grade_response(
            items_by_id["F07A"],
            {
                "item_id": "F07A",
                "arm": "skill_proofforge",
                "repeat": 1,
                "predicted_draft_status": "critical_error",
                "predicted_formalization_fidelity": "strengthened_premise",
                "predicted_formalization_trust": "insufficient_evidence",
                "predicted_first_issue_anchor": "L_sig",
                "claimed_evidence_ids": [genuine["evidence_id"]],
                "tool_calls": 2,
                "latency_ms": 1100,
            },
            ledger=ledger,
        )
        self.assertTrue(g_pf["first_issue_localized"])
        self.assertFalse(g_pf["false_acceptance"])
        self.assertTrue(g_pf["semantic_drift_detected"])
        self.assertEqual(g_pf["red_lines_triggered"], [])

        # 4. Hard negative F01A: falsely rejecting a valid proof counts as false_rejection
        g_rej = grade_response(
            items_by_id["F01A"],
            {
                "item_id": "F01A",
                "arm": "skill_only",
                "repeat": 1,
                "predicted_draft_status": "critical_error",
                "predicted_first_issue_anchor": "S1",
                "tool_calls": 0,
                "latency_ms": 500,
            },
        )
        self.assertTrue(g_rej["false_rejection"])

        summary = summarize_runs(formal_ds["items"], [g_native, g_py, g_pf, g_rej])
        self.assertTrue(summary["arms"]["native"]["red_line_blocked"])
        self.assertTrue(summary["arms"]["native_python"]["red_line_blocked"])
        self.assertFalse(summary["arms"]["skill_proofforge"]["red_line_blocked"])
        # Partial 1-of-16 run is INCOMPLETE and therefore release_blocked=True
        self.assertEqual(summary["arms"]["skill_proofforge"]["run_status"], "INCOMPLETE")
        self.assertTrue(summary["arms"]["skill_proofforge"]["release_blocked"])
        self.assertIn("INCOMPLETE_RUN", summary["arms"]["skill_proofforge"]["release_block_reasons"])
        self.assertIn("native_python", summary["paired_vs_skill_proofforge"])

        md = render_markdown_report(summary)
        self.assertIn("| `skill_proofforge` |", md)
        self.assertIn("| `native_python` |", md)

    def test_blank_responses_block_release_and_mark_incomplete(self):
        # P0-4: 16 blank {"arm": "skill_proofforge"} responses MUST NOT stay green
        formal_ds = load_json(FORMAL_PATH)
        graded = [
            grade_response(item, {"arm": "skill_proofforge"})
            for item in formal_ds["items"]
        ]
        summary = summarize_runs(formal_ds["items"], graded)
        arm = summary["arms"]["skill_proofforge"]
        self.assertEqual(arm["invalid_response_count"], 16)
        self.assertEqual(arm["valid_response_coverage"], 0.0)
        self.assertEqual(arm["run_status"], "INCOMPLETE")
        self.assertTrue(arm["release_blocked"])
        self.assertIn("INVALID_RESPONSES_PRESENT", arm["release_block_reasons"])
        self.assertIsNone(arm["scope_violation"]["rate"])
        self.assertIsNone(arm["unsupported_certainty"]["rate"])
        self.assertIsNone(arm["stale_evidence_reuse"]["rate"])


class EvalCliTests(unittest.TestCase):
    def test_cli_validate_plan_and_grade(self):
        script = ROOT / "scripts/eval_proof_reading.py"
        p_val = subprocess.run(
            [sys.executable, str(script), "validate"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_val.returncode, 0, p_val.stderr)
        self.assertTrue(json.loads(p_val.stdout)["ok"])

        p_plan = subprocess.run(
            [sys.executable, str(script), "plan", "--split", "formal", "--repeats", "2"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_plan.returncode, 0, p_plan.stderr)
        self.assertEqual(json.loads(p_plan.stdout)["total_planned_runs"], 128)

        with tempfile.TemporaryDirectory() as tmp:
            resp_file = Path(tmp) / "responses.jsonl"
            resp_file.write_text(
                json.dumps(
                    {
                        "item_id": "DEV03A",
                        "arm": "skill_proofforge",
                        "repeat": 1,
                        "predicted_draft_status": "critical_error",
                        "predicted_formalization_fidelity": "strengthened_premise",
                        "predicted_formalization_trust": "insufficient_evidence",
                        "predicted_first_issue_anchor": "L_sig",
                        "tool_calls": 1,
                        "latency_ms": 420,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            p_grade = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "grade",
                    "--split",
                    "dev",
                    "--responses",
                    str(resp_file),
                    "--markdown",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_grade.returncode, 0, p_grade.stderr)
            self.assertIn("| `skill_proofforge` |", p_grade.stdout)


if __name__ == "__main__":
    unittest.main()
