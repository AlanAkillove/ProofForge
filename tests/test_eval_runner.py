"""Unit tests for scripts/run_eval_experiment.py (mocked transport, tool loops, blind review)."""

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
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import run_eval_experiment as runner  # noqa: E402
from proofforge.contracts import EvidenceLedger  # noqa: E402
from proofforge.eval_harness import build_run_plan, grade_response, load_json  # noqa: E402

DEV_DS = load_json(ROOT / "evaluation/proof_reading/dev_set.json")


class EvalRunnerTests(unittest.TestCase):
    def test_dry_run_cli_on_dev_and_formal(self):
        script = ROOT / "scripts/run_eval_experiment.py"
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "run",
                    "--split",
                    "dev",
                    "--repeats",
                    "1",
                    "--out-dir",
                    tmp,
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertTrue(out["ok"])
            self.assertEqual(out["planned_runs"], 24)
            self.assertEqual(out["model"], "deepseek-chat")

    def test_skill_proofforge_tool_loop_records_real_ledger_and_grades_cleanly(self):
        item = DEV_DS["items"][0]
        plan = build_run_plan(DEV_DS, arms=("skill_proofforge",), repeats=1)
        run_spec = [p for p in plan if p["item_id"] == item["id"]][0]
        ledger = EvidenceLedger()

        turns = {"count": 0}

        def fake_transport(**kwargs):
            turns["count"] += 1
            if turns["count"] == 1:
                return {
                    "choices": [
                        {
                            "finish_reason": "tool_calls",
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "proofforge_eval_exact",
                                            "arguments": json.dumps(
                                                {
                                                    "expr": {"op": "eq", "lhs": {"int": 2}, "rhs": {"int": 2}},
                                                    "target_claim": {"expected_bool": True},
                                                }
                                            ),
                                        },
                                    }
                                ],
                            },
                        }
                    ]
                }
            # Extract real evidence_id from tool message
            tool_msg = [m for m in kwargs["messages"] if m["role"] == "tool"][-1]
            ev_id = json.loads(tool_msg["content"])["evidence_id"]
            verdict = {
                "predicted_original_claim": item["labels"]["original_claim"],
                "predicted_draft_status": item["labels"]["draft_status"],
                "predicted_formalization_fidelity": item["labels"]["formalization_fidelity"],
                "predicted_formalization_trust": item["labels"]["formalization_trust"],
                "predicted_first_issue_anchor": (
                    item["labels"]["first_issue_anchors"][0]
                    if item["labels"]["first_issue_anchors"]
                    else None
                ),
                "predicted_reusable_claims": item["labels"]["reusable_claims"],
                "claimed_evidence_ids": [ev_id],
            }
            return {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": f"Checked.\n```json_verdict\n{json.dumps(verdict)}\n```",
                        },
                    }
                ]
            }

        raw_rec, struct_resp = runner.run_single_item(
            run_spec,
            item,
            base_url="https://api.deepseek.com/v1",
            api_key="test-key",
            model="deepseek-chat",
            ledger=ledger,
            transport=fake_transport,
        )
        self.assertEqual(raw_rec["tool_calls"], 1)
        self.assertEqual(struct_resp["response_status"], "valid")
        self.assertEqual(len(struct_resp["claimed_evidence_ids"]), 1)

        graded = grade_response(item, struct_resp, ledger=ledger)
        self.assertTrue(graded["valid_response"])
        self.assertEqual(graded["fabricated_evidence_ids"], [])
        self.assertEqual(graded["invalid_evidence_ids"], [])
        self.assertEqual(graded["red_lines_triggered"], [])

    def test_native_python_sandbox_and_blind_review_roundtrip(self):
        item = DEV_DS["items"][0]
        plan = build_run_plan(DEV_DS, arms=("native_python",), repeats=1)
        run_spec = [p for p in plan if p["item_id"] == item["id"]][0]

        turns = {"count": 0}

        def fake_py_transport(**kwargs):
            turns["count"] += 1
            if turns["count"] == 1:
                return {
                    "choices": [
                        {
                            "finish_reason": "tool_calls",
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "call_py",
                                        "type": "function",
                                        "function": {
                                            "name": "run_python",
                                            "arguments": json.dumps({"code": "print(2 + 2)"}),
                                        },
                                    }
                                ],
                            },
                        }
                    ]
                }
            tool_msg = [m for m in kwargs["messages"] if m["role"] == "tool"][-1]
            self.assertEqual(json.loads(tool_msg["content"])["stdout"].strip(), "4")
            verdict = {
                "predicted_original_claim": item["labels"]["original_claim"],
                "predicted_draft_status": item["labels"]["draft_status"],
                "predicted_formalization_fidelity": item["labels"]["formalization_fidelity"],
                "predicted_formalization_trust": item["labels"]["formalization_trust"],
                "predicted_first_issue_anchor": None,
                "predicted_reusable_claims": [],
                "claimed_evidence_ids": [],
            }
            return {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": f"```json_verdict\n{json.dumps(verdict)}\n```",
                        },
                    }
                ]
            }

        raw_rec, struct_resp = runner.run_single_item(
            run_spec,
            item,
            base_url="https://api.deepseek.com/v1",
            api_key="test-key",
            model="deepseek-chat",
            ledger=None,
            transport=fake_py_transport,
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "raw_outputs.jsonl"
            resp_path = tmp_path / "responses.jsonl"
            pack_path = tmp_path / "blind_pack.jsonl"
            key_path = tmp_path / "blind_key.json"
            merged_path = tmp_path / "merged_responses.jsonl"

            raw_path.write_text(json.dumps(raw_rec) + "\n", encoding="utf-8")
            resp_path.write_text(json.dumps(struct_resp) + "\n", encoding="utf-8")

            exported = runner.export_blind_review(raw_path, pack_path, key_path, seed=42)
            self.assertEqual(exported, 1)
            pack_item = json.loads(pack_path.read_text(encoding="utf-8").strip())
            # Must not leak arm or model into blind pack
            self.assertNotIn("arm", pack_item)
            self.assertNotIn("model", pack_item)

            # Simulate human blind reviewer filling flags
            pack_item["flags_to_fill"]["scope_violation"] = False
            pack_item["flags_to_fill"]["unsupported_certainty"] = False
            pack_item["flags_to_fill"]["reused_stale_evidence"] = False
            pack_path.write_text(json.dumps(pack_item) + "\n", encoding="utf-8")

            merged_n = runner.merge_blind_review(resp_path, pack_path, key_path, merged_path)
            self.assertEqual(merged_n, 1)
            merged_resp = json.loads(merged_path.read_text(encoding="utf-8").strip())
            self.assertEqual(merged_resp["flags_source"], "human_blind_review")
            self.assertFalse(merged_resp["flags"]["scope_violation"])


if __name__ == "__main__":
    unittest.main()
