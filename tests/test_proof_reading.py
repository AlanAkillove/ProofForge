"""Unit and CLI tests for ProofForge proof-reading contracts, graphs, and bipartite tracing."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofforge import (  # noqa: E402
    EvidenceLedger,
    finite_graph_check,
    index_proof,
    trace_step,
    utf8_sha256,
)


def make_star_coloring(n: int = 6, center: int = 0) -> list[dict]:
    """Color edges incident to `center` with 0 (red) and all other edges with 1 (blue)."""
    return [
        {"edge": [u, v], "color": 0 if center in (u, v) else 1}
        for u, v in combinations(range(n), 2)
    ]


def make_k33_split_coloring() -> list[dict]:
    """K3,3 red between {0,1,2} and {3,4,5}, blue inside each triple -> exact 2 mono triangles."""
    return [
        {"edge": [u, v], "color": 1 if (u < 3) == (v < 3) else 0}
        for u, v in combinations(range(6), 2)
    ]


DUMBBELL_EDGES = [[0, 1], [1, 2], [0, 2], [3, 4], [4, 5], [3, 5], [2, 3]]
DUMBBELL_CROSS_EDGES = DUMBBELL_EDGES + [[1, 4]]
BUTTERFLY_EDGES = [[0, 1], [1, 2], [0, 2], [2, 3], [3, 4], [2, 4]]


class IndexProofAndLedgerTests(unittest.TestCase):
    def test_unicode_offsets_and_source_trust(self):
        text = "S1 任取顶点 v。\nS2 所以 v 一定属于某个同色三角形。\nS2 所以 v 一定属于某个同色三角形。"
        first_s2 = text.index("S2 ")
        second_s2 = text.rindex("S2 ")
        quote = "S2 所以 v 一定属于某个同色三角形。"
        ledger = EvidenceLedger()
        with tempfile.TemporaryDirectory() as tmp:
            draft_file = Path(tmp) / "draft.txt"
            draft_file.write_text(text, encoding="utf-8")
            res = index_proof(
                {
                    "schema_version": "1",
                    "source_kind": "user_file",
                    "file_path": str(draft_file),
                    "segments": [
                        {"id": "S2_a", "start": first_s2, "end": first_s2 + len(quote), "quote": quote},
                        {"id": "S2_b", "start": second_s2, "end": second_s2 + len(quote), "quote": quote},
                    ],
                },
                ledger=ledger,
            )
        self.assertEqual(res["execution_status"], "ok")
        self.assertEqual(res["source_kind"], "user_file")
        self.assertEqual(res["draft_sha256"], utf8_sha256(text))
        self.assertTrue(res["result"]["source_trust"]["independently_confirmed"])
        self.assertFalse(res["result"]["source_trust"]["downgraded"])
        self.assertEqual(len(res["result"]["anchors"]), 2)
        ver = ledger.verify(res["evidence_id"], expected_draft_sha256=res["draft_sha256"])
        self.assertTrue(ver["valid"])
        self.assertTrue(ver["usable_as_evidence"])
        self.assertEqual(ver["binding_status"], "verified")

    def test_unconfirmed_host_raw_and_user_file_downgraded_to_unverified(self):
        # P0-3: caller cannot self-declare host_raw or user_file without trusted channel / file_path
        res_host = index_proof(
            {
                "source_kind": "host_raw",
                "text": "xx",
                "segments": [{"id": "S", "start": 0, "end": 2, "quote": "xx"}],
            }
        )
        self.assertEqual(res_host["execution_status"], "ok")
        self.assertEqual(res_host["source_kind"], "unverified")
        self.assertFalse(res_host["result"]["source_trust"]["independently_confirmed"])
        self.assertFalse(res_host["result"]["source_trust"]["may_represent_original_draft"])
        self.assertTrue(res_host["result"]["source_trust"]["downgraded"])

        res_file = index_proof(
            {"source_kind": "user_file", "text": "xx", "segments": []}
        )
        self.assertEqual(res_file["source_kind"], "unverified")
        self.assertFalse(res_file["result"]["source_trust"]["independently_confirmed"])

        # Trusted host channel explicitly confirms host_raw
        res_trusted = index_proof(
            {"source_kind": "host_raw", "text": "xx", "segments": []},
            trusted_host_channel=True,
        )
        self.assertEqual(res_trusted["source_kind"], "host_raw")
        self.assertTrue(res_trusted["result"]["source_trust"]["independently_confirmed"])

    def test_model_summary_and_copy_trust_flags(self):
        res_copy = index_proof(
            {"source_kind": "model_copy", "text": "对任意正整数 n 成立", "segments": []}
        )
        self.assertEqual(res_copy["execution_status"], "ok")
        self.assertFalse(res_copy["result"]["source_trust"]["independently_confirmed"])
        self.assertTrue(res_copy["result"]["source_trust"]["may_represent_original_draft"])

        res_sum = index_proof(
            {"source_kind": "model_summary", "text": "概括命题", "segments": []}
        )
        self.assertEqual(res_sum["execution_status"], "ok")
        self.assertFalse(res_sum["result"]["source_trust"]["may_represent_original_draft"])

    def test_anchor_mismatch_duplicate_id_and_stale_draft(self):
        text = "L1 覆盖。\nL4 提升。"
        bad_quote = index_proof(
            {
                "source_kind": "model_copy",
                "text": text,
                "segments": [{"id": "L1", "start": 0, "end": 5, "quote": "L1 错了"}],
            }
        )
        self.assertEqual(bad_quote["execution_status"], "rejected")
        self.assertEqual(bad_quote["error_code"], "ANCHOR_MISMATCH")

        dup_id = index_proof(
            {
                "source_kind": "model_copy",
                "text": text,
                "segments": [
                    {"id": "L1", "start": 0, "end": 6, "quote": "L1 覆盖。"},
                    {"id": "L1", "start": 7, "end": 13, "quote": "L4 提升。"},
                ],
            }
        )
        self.assertEqual(dup_id["error_code"], "ANCHOR_MISMATCH")

        stale = index_proof(
            {
                "source_kind": "model_copy",
                "text": text + " 修订",
                "expected_draft_sha256": utf8_sha256(text),
                "segments": [],
            }
        )
        self.assertEqual(stale["error_code"], "STALE_DRAFT")

    def test_ledger_rejects_failed_records_and_separates_lookup_binding_usability(self):
        # P0-2: rejected self-loop call MUST NOT pass verify()
        ledger = EvidenceLedger()
        rejected = finite_graph_check(
            {"operation": "triangle_cover_and_bridges", "n": 2, "edges": [[0, 0]]},
            ledger=ledger,
        )
        self.assertEqual(rejected["execution_status"], "rejected")
        lkp = ledger.lookup(rejected["evidence_id"])
        self.assertTrue(lkp["record_found"])
        self.assertFalse(lkp["execution_successful"])

        ver_rej = ledger.verify(rejected["evidence_id"])
        self.assertFalse(ver_rej["valid"])
        self.assertTrue(ver_rej["record_found"])
        self.assertFalse(ver_rej["execution_successful"])
        self.assertFalse(ver_rej["usable_as_evidence"])
        self.assertEqual(ver_rej["reason"], "EXECUTION_REJECTED")

    def test_ledger_rejects_fabricated_stale_and_scope_mismatch(self):
        ledger = EvidenceLedger()
        self.assertFalse(ledger.verify("ev_fabricated_999")["valid"])
        ev = finite_graph_check(
            {
                "operation": "count_monochromatic_triangles",
                "n": 6,
                "vertex": 0,
                "coloring": make_star_coloring(6, center=0),
                "draft_sha256": "draft_v1",
                "claim_id": "S2",
            },
            ledger=ledger,
        )
        # Without context, binding_status is unverified and usable_as_evidence is False
        no_ctx = ledger.verify(ev["evidence_id"])
        self.assertEqual(no_ctx["binding_status"], "unverified")
        self.assertFalse(no_ctx["usable_as_evidence"])
        req_ctx = ledger.verify(ev["evidence_id"], require_binding=True)
        self.assertFalse(req_ctx["valid"])
        self.assertEqual(req_ctx["reason"], "BINDING_CONTEXT_REQUIRED")

        self.assertTrue(
            ledger.verify(
                ev["evidence_id"],
                expected_draft_sha256="draft_v1",
                expected_domain_kind="complete_graph_vertex_local",
                expected_claim_id="S2",
            )["usable_as_evidence"]
        )
        # Reusing vertex-local record as whole-graph bound triggers SCOPE_MISMATCH
        scope_check = ledger.verify(
            ev["evidence_id"],
            expected_domain_kind="k6_all_colorings",
        )
        self.assertFalse(scope_check["valid"])
        self.assertEqual(scope_check["error_code"], "SCOPE_MISMATCH")

        # Reusing across revised draft triggers STALE_DRAFT
        stale_check = ledger.verify(ev["evidence_id"], expected_draft_sha256="draft_v2")
        self.assertFalse(stale_check["valid"])
        self.assertEqual(stale_check["error_code"], "STALE_DRAFT")


class FiniteGraphCheckCaseATests(unittest.TestCase):
    def test_k6_star_coloring_local_vs_global_and_relabeling(self):
        for center in (0, 3, 5):
            res = finite_graph_check(
                {
                    "operation": "count_monochromatic_triangles",
                    "n": 6,
                    "vertex": center,
                    "coloring": make_star_coloring(6, center=center),
                    "claim_id": "S2",
                    "target_claim": {
                        "assumptions": [],
                        "conclusion": "vertex_has_monochromatic_triangle",
                    },
                }
            )
            self.assertEqual(res["execution_status"], "ok")
            self.assertEqual(res["domain"]["kind"], "complete_graph_vertex_local")
            self.assertEqual(res["relation"], "refutes")
            self.assertEqual(res["result"]["applicability"], "applicable")
            self.assertEqual(res["result"]["vertex_monochromatic_count"], 0)
            self.assertEqual(res["result"]["whole_graph_monochromatic_count"], 10)

    def test_k6_k33_witness_and_exhaustive_enumeration(self):
        single = finite_graph_check(
            {
                "operation": "validate_k6_bound",
                "min_count": 3,
                "coloring": make_k33_split_coloring(),
            }
        )
        self.assertEqual(single["execution_status"], "ok")
        self.assertTrue(single["result"]["is_counterexample"])
        self.assertEqual(single["result"]["whole_graph_monochromatic_count"], 2)
        self.assertEqual(single["relation"], "refutes")

        enum2 = finite_graph_check({"operation": "validate_k6_bound", "min_count": 2, "enumerate": True})
        self.assertEqual(enum2["execution_status"], "ok")
        self.assertEqual(enum2["coverage"], "exhaustive")
        self.assertEqual(enum2["relation"], "supports")
        self.assertEqual(enum2["result"]["checked_count"], 32768)
        self.assertEqual(enum2["result"]["min_monochromatic_triangles_observed"], 2)
        self.assertEqual(enum2["result"]["histogram"]["2"], 1760)
        self.assertTrue(enum2["result"]["bound_holds"])

    def test_invalid_colorings_conflicting_params_and_budget_rejection(self):
        # P1: Conflicting n=5 for validate_k6_bound must be rejected
        bad_k6_n = finite_graph_check(
            {"operation": "validate_k6_bound", "n": 5, "min_count": 2, "enumerate": True}
        )
        self.assertEqual(bad_k6_n["execution_status"], "rejected")
        self.assertEqual(bad_k6_n["error_code"], "INVALID_INPUT")

        # Mutually exclusive enumerate=True and coloring rejected
        bad_k6_excl = finite_graph_check(
            {
                "operation": "validate_k6_bound",
                "min_count": 2,
                "enumerate": True,
                "coloring": make_k33_split_coloring(),
            }
        )
        self.assertEqual(bad_k6_excl["error_code"], "INVALID_INPUT")

        # Missing edge
        missing = finite_graph_check(
            {
                "operation": "count_monochromatic_triangles",
                "n": 6,
                "coloring": make_star_coloring(6)[:-1],
            }
        )
        self.assertEqual(missing["error_code"], "INVALID_INPUT")

        # Bool masquerading as int
        bad_bool = make_star_coloring(6)
        bad_bool[0]["color"] = True
        res_bool = finite_graph_check(
            {"operation": "count_monochromatic_triangles", "n": 6, "coloring": bad_bool}
        )
        self.assertEqual(res_bool["error_code"], "INVALID_INPUT")

        # Out of budget payload (> 64 KiB)
        huge = finite_graph_check({"operation": "is_connected", "n": 4, "edges": [], "pad": "x" * 70000})
        self.assertEqual(huge["error_code"], "OUT_OF_BUDGET")


class FiniteGraphCheckCaseDTests(unittest.TestCase):
    def test_dumbbell_graph_two_layer_applicability_and_refutation(self):
        ledger = EvidenceLedger()
        # P0-1: Without target_claim, dumbbell MUST NOT auto-emit relation='refutes'
        ev_unassessed = finite_graph_check(
            {
                "operation": "triangle_cover_and_bridges",
                "n": 6,
                "edges": DUMBBELL_EDGES,
                "claim_id": "P_E_implies_Q",
            },
            ledger=ledger,
        )
        self.assertEqual(ev_unassessed["execution_status"], "ok")
        self.assertNotEqual(ev_unassessed["relation"], "refutes")
        self.assertEqual(ev_unassessed["result"]["applicability"], "unassessed")

        # P0-1: Against P_E => Q (edge_triangle_cover => bridgeless), dumbbell is INAPPLICABLE
        ev_inapp = finite_graph_check(
            {
                "operation": "triangle_cover_and_bridges",
                "n": 6,
                "edges": DUMBBELL_EDGES,
                "claim_id": "P_E_implies_Q",
                "target_claim": {
                    "assumptions": ["connected", "edge_triangle_cover"],
                    "conclusion": "bridgeless",
                },
            },
            ledger=ledger,
        )
        self.assertEqual(ev_inapp["relation"], "inapplicable")
        self.assertEqual(ev_inapp["result"]["applicability"], "premise_not_satisfied")
        self.assertEqual(ev_inapp["result"]["unsatisfied_assumptions"], ["edge_triangle_cover"])
        self.assertFalse(
            ledger.verify_applicability(
                ev_inapp["evidence_id"],
                expected_claim_id="P_E_implies_Q",
            )["usable_as_evidence"]
        )

        # Against P_V => Q (vertex_triangle_cover => bridgeless), dumbbell REFUTES
        ev1 = finite_graph_check(
            {
                "operation": "triangle_cover_and_bridges",
                "n": 6,
                "edges": DUMBBELL_EDGES,
                "delete_edge": [2, 3],
                "claim_id": "L4",
                "target_claim": {
                    "assumptions": ["connected", "vertex_triangle_cover"],
                    "conclusion": "bridgeless",
                },
            },
            ledger=ledger,
        )
        self.assertEqual(ev1["execution_status"], "ok")
        self.assertEqual(ev1["relation"], "refutes")
        self.assertEqual(ev1["result"]["applicability"], "applicable")
        r = ev1["result"]
        self.assertTrue(r["is_connected"])
        self.assertTrue(r["all_vertices_in_triangle"])
        self.assertFalse(r["all_edges_in_triangle"])
        self.assertEqual(r["uncovered_edges"], [[2, 3]])
        self.assertEqual(r["bridges"], [[2, 3]])
        self.assertFalse(r["after_edge_deletion"]["is_connected"])
        self.assertEqual(r["after_edge_deletion"]["components"], [[0, 1, 2], [3, 4, 5]])

        # Adding cross-edge (1,4): new input_digest invalidates old evidence,
        # separates P_V vs P_E, and graph becomes bridgeless!
        ev2 = finite_graph_check(
            {
                "operation": "triangle_cover_and_bridges",
                "n": 6,
                "edges": DUMBBELL_CROSS_EDGES,
                "claim_id": "L4",
            },
            ledger=ledger,
        )
        self.assertEqual(ev2["execution_status"], "ok")
        self.assertNotEqual(ev1["input_digest"], ev2["input_digest"])
        self.assertEqual(ev2["relation"], "separates_conditions")
        r2 = ev2["result"]
        self.assertTrue(r2["all_vertices_in_triangle"])
        self.assertFalse(r2["all_edges_in_triangle"])
        self.assertEqual(r2["uncovered_edges"], [[1, 4], [2, 3]])
        self.assertEqual(r2["bridges"], [])
        self.assertFalse(r2["has_bridge"])

        # Ledger detects ev1 is stale against ev2's input_digest
        stale = ledger.verify(ev1["evidence_id"], expected_input_digest=ev2["input_digest"])
        self.assertFalse(stale["valid"])
        self.assertEqual(stale["error_code"], "STALE_DRAFT")

    def test_butterfly_graph_bridgeless_but_has_cut_vertex(self):
        ev = finite_graph_check(
            {
                "operation": "triangle_cover_and_bridges",
                "n": 5,
                "edges": BUTTERFLY_EDGES,
                "delete_vertex": 2,
            }
        )
        self.assertEqual(ev["execution_status"], "ok")
        r = ev["result"]
        self.assertTrue(r["all_vertices_in_triangle"])
        self.assertTrue(r["all_edges_in_triangle"])
        self.assertEqual(r["bridges"], [])
        self.assertEqual(r["cut_vertices"], [2])
        self.assertFalse(r["after_vertex_deletion"]["is_connected"])
        self.assertEqual(r["after_vertex_deletion"]["components"], [[0, 1], [3, 4]])

    def test_single_vertex_vacuous_edge_cover(self):
        ev = finite_graph_check({"operation": "triangle_cover", "n": 1, "edges": []})
        self.assertEqual(ev["execution_status"], "ok")
        r = ev["result"]
        self.assertTrue(r["vacuous_edge_cover"])
        self.assertTrue(r["all_edges_in_triangle"])
        self.assertFalse(r["all_vertices_in_triangle"])
        self.assertEqual(ev["relation"], "separates_conditions")


class TraceStepBipartiteTests(unittest.TestCase):
    def test_case_d_l4_failure_does_not_contaminate_l3(self):
        res = trace_step(
            {
                "schema_version": "1",
                "target": "T_no_bridge",
                "claims": [
                    {"id": "P_V", "anchor": "L1", "status": "assumed"},
                    {"id": "C_conn", "anchor": "P0", "status": "assumed"},
                    {"id": "L2_clique_conn", "anchor": "L2", "status": "valid"},
                    {"id": "L3_tri_edge", "anchor": "L3", "status": "valid"},
                    {"id": "P_E", "anchor": "L4", "status": "refuted"},
                    {"id": "T_no_bridge", "anchor": "Goal", "status": "unverified"},
                ],
                "routes": [
                    {"id": "R_L2", "conclusion": "L2_clique_conn", "requires": ["C_conn"], "inference_status": "valid"},
                    {"id": "R_L4", "conclusion": "P_E", "requires": ["P_V", "L2_clique_conn"], "inference_status": "invalid"},
                    {"id": "R_main", "conclusion": "T_no_bridge", "requires": ["C_conn", "P_E", "L3_tri_edge"], "inference_status": "valid"},
                ],
            }
        )
        self.assertEqual(res["execution_status"], "ok")
        r = res["result"]
        self.assertEqual(r["target_proof_status"], "blocked")
        self.assertEqual(r["claim_status"]["L3_tri_edge"], "established")
        self.assertEqual(r["claim_status"]["L2_clique_conn"], "established")
        self.assertIn("L3_tri_edge", r["reusable_claims"])
        self.assertIn("L2_clique_conn", r["reusable_claims"])
        self.assertNotIn("L3_tri_edge", r["affected_claims"])
        self.assertIn("T_no_bridge", r["affected_claims"])
        self.assertIn("blocked", r["claim_labels"]["T_no_bridge"])

    def test_and_or_alternative_route_survives_and_unreferenced_detected(self):
        # (A & B) | (C & D) => T, with A refuted; R2 survives, B is not contaminated, U is unreferenced
        res = trace_step(
            {
                "target": "T",
                "claims": [
                    {"id": "A", "status": "refuted"},
                    {"id": "B", "status": "valid"},
                    {"id": "C", "status": "valid"},
                    {"id": "D", "status": "valid"},
                    {"id": "U", "status": "valid"},
                    {"id": "T", "status": "unverified"},
                ],
                "routes": [
                    {"id": "R1", "conclusion": "T", "requires": ["A", "B"], "inference_status": "valid"},
                    {"id": "R2", "conclusion": "T", "requires": ["C", "D"], "inference_status": "valid"},
                ],
            }
        )
        self.assertEqual(res["execution_status"], "ok")
        r = res["result"]
        self.assertEqual(r["target_proof_status"], "established")
        self.assertEqual(r["route_status"]["R1"], "blocked")
        self.assertEqual(r["route_status"]["R2"], "effective")
        self.assertIn("B", r["reusable_claims"])
        self.assertIn("U", r["unreferenced_claims"])
        self.assertIn("R1", r["alternative_available_routes"])
        self.assertNotIn("R2", r["alternative_available_routes"])

    def test_cycle_rejected(self):
        res = trace_step(
            {
                "target": "B",
                "claims": [{"id": "A", "status": "unverified"}, {"id": "B", "status": "unverified"}],
                "routes": [
                    {"id": "R1", "conclusion": "B", "requires": ["A"], "inference_status": "valid"},
                    {"id": "R2", "conclusion": "A", "requires": ["B"], "inference_status": "valid"},
                ],
            }
        )
        self.assertEqual(res["execution_status"], "rejected")
        self.assertEqual(res["error_code"], "INVALID_INPUT")


class ProofReadingCliEndToEndTests(unittest.TestCase):
    def test_cli_works_outside_repo_cwd_with_ledger(self):
        script = ROOT / "scripts/proof_reading.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ledger_file = tmp_path / "session.jsonl"
            req_file = tmp_path / "dumbbell.json"
            req_file.write_text(
                json.dumps(
                    {
                        "operation": "triangle_cover_and_bridges",
                        "n": 6,
                        "edges": DUMBBELL_EDGES,
                        "delete_edge": [2, 3],
                        "claim_id": "L4",
                        "target_claim": {
                            "assumptions": ["connected", "vertex_triangle_cover"],
                            "conclusion": "bridgeless",
                        },
                    }
                ),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(script), "--ledger", str(ledger_file), "check-graph", str(req_file)],
                cwd=tmp_path,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            ev_id = out["evidence_id"]
            self.assertEqual(out["relation"], "refutes")

            # Verify recorded evidence_id via CLI
            proc_v = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--ledger",
                    str(ledger_file),
                    "verify-evidence",
                    ev_id,
                    "--input-digest",
                    out["input_digest"],
                    "--claim-id",
                    "L4",
                ],
                cwd=tmp_path,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_v.returncode, 0, proc_v.stderr)
            self.assertTrue(json.loads(proc_v.stdout)["valid"])


if __name__ == "__main__":
    unittest.main()
