"""Stage 3-4 tests: eval_exact budgets, Case B/C checks, D-Research Theta trace, and D1 Lean audit."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofforge import EvidenceLedger, eval_exact, trace_step  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import audit_lean  # noqa: E402

sys.path.pop(0)


class EvalExactTests(unittest.TestCase):
    def test_case_c_exact_rational_power_comparison(self):
        ledger = EvidenceLedger()
        res = eval_exact(
            {
                "schema_version": "1",
                "claim_id": "S2_N10",
                "target_claim": {"expected_bool": True},
                "expr": {
                    "op": "gt",
                    "lhs": {"op": "pow", "base": {"rat": [19, 20]}, "exp": 10},
                    "rhs": {"rat": [1, 2]},
                },
            },
            ledger=ledger,
        )
        self.assertEqual(res["execution_status"], "ok")
        self.assertEqual(res["coverage"], "decisive_witness")
        self.assertEqual(res["relation"], "supports")
        self.assertEqual(res["result"]["applicability"], "applicable")
        self.assertEqual(res["result"]["output"], {"type": "bool", "value": True})
        self.assertEqual(res["result"]["lhs"]["exact"], "6131066257801/10240000000000")
        self.assertEqual(res["result"]["rhs"]["exact"], "1/2")
        self.assertTrue(ledger.verify(res["evidence_id"], expected_claim_id="S2_N10")["usable_as_evidence"])

        # Without target_claim, boolean False does NOT auto-emit relation='refutes'
        unbound = eval_exact({"expr": {"op": "gt", "lhs": {"int": 1}, "rhs": {"int": 2}}})
        self.assertEqual(unbound["execution_status"], "ok")
        self.assertEqual(unbound["relation"], "illustrates")
        self.assertEqual(unbound["result"]["applicability"], "unassessed")

    def test_case_b_odd_part_divides_and_pairwise_subset(self):
        odd12 = eval_exact({"expr": {"op": "odd_part", "arg": {"int": 12}}})
        self.assertEqual(odd12["execution_status"], "ok")
        self.assertEqual(odd12["result"]["output"], {"type": "int", "value": "3"})

        not_div = eval_exact({"expr": {"op": "divides", "lhs": {"int": 6}, "rhs": {"int": 10}}})
        self.assertEqual(not_div["execution_status"], "ok")
        self.assertEqual(not_div["result"]["output"], {"type": "bool", "value": False})

        # n=5, upper bound 2n+1=11 -> {6,7,8,9,10,11} is pairwise non-divisible
        ce = eval_exact({"expr": {"op": "pairwise_not_divisible", "values": [6, 7, 8, 9, 10, 11]}})
        self.assertEqual(ce["execution_status"], "ok")
        self.assertEqual(ce["result"]["output"], {"type": "bool", "value": True})
        self.assertEqual(ce["result"]["divisible_pair_count"], 0)

        # Factor-3 variant: {2,3,4,5} has 2|4 so original conclusion still holds
        f3 = eval_exact({"expr": {"op": "pairwise_not_divisible", "values": [2, 3, 4, 5]}})
        self.assertEqual(f3["execution_status"], "ok")
        self.assertEqual(f3["result"]["output"], {"type": "bool", "value": False})
        self.assertEqual(f3["result"]["divisible_pairs"], [[2, 4]])

    def test_pre_execution_budgets_and_type_rejection(self):
        # Exponent > 1024 rejected before computing
        big_exp = eval_exact({"expr": {"op": "pow", "base": {"int": 2}, "exp": 10000}})
        self.assertEqual(big_exp["execution_status"], "rejected")
        self.assertEqual(big_exp["error_code"], "OUT_OF_BUDGET")

        # Bit growth > 4096 rejected before computing (2^1000)^5 = 2^5000
        big_bits = eval_exact(
            {
                "expr": {
                    "op": "pow",
                    "base": {"op": "pow", "base": {"int": 2}, "exp": 1000},
                    "exp": 5,
                }
            }
        )
        self.assertEqual(big_bits["execution_status"], "rejected")
        self.assertEqual(big_bits["error_code"], "OUT_OF_BUDGET")

        # Depth > 24 rejected
        expr: dict = {"int": 1}
        for _ in range(30):
            expr = {"op": "abs", "arg": expr}
        deep = eval_exact({"expr": expr})
        self.assertEqual(deep["error_code"], "OUT_OF_BUDGET")

        # Float and bool rejected
        self.assertEqual(eval_exact({"expr": {"int": True}})["error_code"], "INVALID_INPUT")
        self.assertEqual(eval_exact({"expr": {"rat": [1.5, 2]}})["error_code"], "INVALID_INPUT")

        # Undefined operations
        self.assertEqual(
            eval_exact({"expr": {"op": "div", "lhs": {"int": 1}, "rhs": {"int": 0}}})["error_code"],
            "UNDEFINED",
        )
        self.assertEqual(
            eval_exact({"expr": {"op": "pow", "base": {"int": 0}, "exp": 0}})["error_code"],
            "UNDEFINED",
        )
        self.assertEqual(
            eval_exact({"expr": {"op": "odd_part", "arg": {"int": 0}}})["error_code"],
            "UNDEFINED",
        )
        self.assertEqual(
            eval_exact({"expr": {"op": "pow", "base": {"int": 2}, "exp": -1}})["error_code"],
            "UNSUPPORTED",
        )

    def test_cli_eval_exact_via_stdin(self):
        script = ROOT / "scripts/proof_reading.py"
        payload = {
            "expr": {
                "op": "gt",
                "lhs": {"op": "pow", "base": {"rat": [19, 20]}, "exp": 10},
                "rhs": {"rat": [1, 2]},
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            ledger_file = Path(tmp) / "ledger.jsonl"
            proc = subprocess.run(
                [sys.executable, str(script), "--ledger", str(ledger_file), "eval-exact", "-"],
                input=json.dumps(payload),
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(out["result"]["output"]["value"], True)
            self.assertEqual(out["result"]["lhs"]["exact"], "6131066257801/10240000000000")


class DResearchThetaBridgeTests(unittest.TestCase):
    """Bipartite dependency replay of the controlled Theta bridge audit (case01 vs case02)."""

    def _theta_graph(self, ncard_status: str, ncard_material: str = "provided") -> dict:
        return {
            "schema_version": "1",
            "target": "connectedAfterDelete_iff_N_indep",
            "claims": [
                {"id": "model_classification", "status": "valid", "material_status": "provided"},
                {"id": "connected_of_N_indep", "status": "valid", "material_status": "provided"},
                {"id": "injOn_of_connected", "status": "valid", "material_status": "provided"},
                {"id": "N_indep_iff_prime", "status": "valid", "material_status": "provided"},
                {
                    "id": "ncard_le_three_of_connected",
                    "status": ncard_status,
                    "material_status": ncard_material,
                },
                {"id": "N_indep_of_connected", "status": "unverified", "material_status": "provided"},
                {"id": "connectedAfterDelete_iff_N_indep", "status": "unverified", "material_status": "provided"},
            ],
            "routes": [
                {
                    "id": "R_forward",
                    "conclusion": "N_indep_of_connected",
                    "requires": ["injOn_of_connected", "N_indep_iff_prime", "ncard_le_three_of_connected"],
                    "inference_status": "valid",
                },
                {
                    "id": "R_iff",
                    "conclusion": "connectedAfterDelete_iff_N_indep",
                    "requires": ["connected_of_N_indep", "N_indep_of_connected"],
                    "inference_status": "valid",
                },
            ],
        }

    def test_case01_missing_cardinality_blocks_bridge_only(self):
        # P0-5: Missing lemma is encoded as status="unverified" + material_status="missing", NOT "refuted"
        res = trace_step(self._theta_graph(ncard_status="unverified", ncard_material="missing"))
        self.assertEqual(res["execution_status"], "ok")
        r = res["result"]
        self.assertEqual(r["target_proof_status"], "blocked_missing_material")
        self.assertFalse(r["established_under_declared_routes"])
        self.assertEqual(r["claim_status"]["ncard_le_three_of_connected"], "missing_material")
        self.assertEqual(r["claim_status"]["N_indep_of_connected"], "blocked_missing_material")
        self.assertEqual(r["missing_material_claims"], ["ncard_le_three_of_connected"])
        self.assertIn("NOT been mathematically refuted", r["target_truth_note"])
        # Abstract model classification and backward lemma remain uncontaminated and reusable
        self.assertIn("model_classification", r["reusable_claims"])
        self.assertIn("model_classification", r["unreferenced_claims"])
        self.assertIn("connected_of_N_indep", r["reusable_claims"])
        self.assertNotIn("connected_of_N_indep", r["affected_claims"])
        self.assertNotIn("connected_of_N_indep", r["missing_affected_claims"])

    def test_case02_with_cardinality_bound_establishes_bridge(self):
        res = trace_step(self._theta_graph(ncard_status="valid", ncard_material="provided"))
        self.assertEqual(res["execution_status"], "ok")
        r = res["result"]
        self.assertEqual(r["target_proof_status"], "established")
        self.assertTrue(r["established_under_declared_routes"])
        self.assertEqual(r["claim_status"]["N_indep_of_connected"], "established")

    def test_zero_premise_valid_route_requires_explicit_justification(self):
        bad = trace_step(
            {
                "target": "T",
                "claims": [{"id": "T", "status": "unverified"}],
                "routes": [{"id": "R0", "conclusion": "T", "requires": [], "inference_status": "valid"}],
            }
        )
        self.assertEqual(bad["execution_status"], "rejected")
        self.assertEqual(bad["error_code"], "INVALID_INPUT")

        ok = trace_step(
            {
                "target": "T",
                "claims": [{"id": "T", "status": "unverified"}],
                "routes": [
                    {
                        "id": "R0",
                        "conclusion": "T",
                        "requires": [],
                        "inference_status": "valid",
                        "justification": "definition",
                    }
                ],
            }
        )
        self.assertEqual(ok["execution_status"], "ok")
        self.assertTrue(ok["result"]["established_under_declared_routes"])


@unittest.skipUnless(os.environ.get("PROOFFORGE_TEST_LEAN") == "1", "set PROOFFORGE_TEST_LEAN=1")
class D1LeanLiveFixtureTests(unittest.TestCase):
    def test_triangle_bridge_fixture_passes_cleanly(self):
        report, code = audit_lean.audit("triangle-bridge")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "PASS")
        decl = report["declarations"]["no_bridge_of_triangle_cover"]
        self.assertEqual(decl["status"], "PASS")
        self.assertEqual(decl["rejected"], [])
        self.assertNotIn("sorryAx", decl["axioms"])


if __name__ == "__main__":
    unittest.main()
