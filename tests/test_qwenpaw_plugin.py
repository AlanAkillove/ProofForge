"""Integration tests for qwenpaw_plugin/proofforge (bundle parity + real QwenPaw PluginTestHost)."""

from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "qwenpaw_plugin/proofforge"

try:
    from qwenpaw.plugins.testing import PluginTestHost  # type: ignore

    HAS_QWENPAW = True
except ImportError:
    HAS_QWENPAW = False


class QwenPawBundleParityTests(unittest.TestCase):
    """Always runs in standard Python env: ensures plugin bundle is self-contained and in sync."""

    def test_manifest_and_bundled_core_files_in_sync(self):
        manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "proofforge")
        self.assertEqual(manifest["entry"]["backend"], "main.py")
        self.assertIn("tools", manifest["sdk"]["capabilities"])
        self.assertIn("storage", manifest["sdk"]["capabilities"])

        for name in (
            "__init__.py",
            "contracts.py",
            "index_proof.py",
            "finite_graph.py",
            "eval_exact.py",
            "trace_step.py",
        ):
            src = (ROOT / "proofforge" / name).read_bytes()
            bundled = (PLUGIN_DIR / "core" / name).read_bytes()
            self.assertEqual(
                bundled,
                src,
                f"Bundled qwenpaw_plugin/proofforge/core/{name} is out of sync with proofforge/{name}",
            )


@unittest.skipUnless(HAS_QWENPAW, "qwenpaw SDK not installed in this interpreter")
class QwenPawRuntimeHostTests(unittest.TestCase):
    """Runs against the real QwenPaw PluginTestHost (load, call all 5 tools, reload, unload)."""

    def test_full_plugin_lifecycle_and_three_reproducible_cases(self):
        async def scenario() -> None:
            with tempfile.TemporaryDirectory() as tmp:
                async with PluginTestHost(Path(tmp)) as host:
                    loaded = await host.load(PLUGIN_DIR)

                    # Case 1 (Case D): index -> dumbbell -> cross-edge (1,4) -> verify stale -> trace_step
                    draft_text = "L1 覆盖。\nL3 三角形边可删。\nL4 提升。"
                    r_idx = await host.call_tool(
                        "proofforge_index_proof",
                        {
                            "source_kind": "model_copy",
                            "text": draft_text,
                            "segments": [
                                {"id": "L1", "start": 0, "end": 6, "quote": "L1 覆盖。"},
                                {"id": "L4", "start": 18, "end": 24, "quote": "L4 提升。"},
                            ],
                        },
                    )
                    self.assertFalse(r_idx.is_error)
                    idx_data = json.loads(r_idx.content[0].text)
                    self.assertEqual(idx_data["execution_status"], "ok")
                    self.assertFalse(idx_data["result"]["source_trust"]["independently_confirmed"])
                    draft_sha = idx_data["draft_sha256"]

                    dumbbell = [[0, 1], [1, 2], [0, 2], [3, 4], [4, 5], [3, 5], [2, 3]]
                    r_d1 = await host.call_tool(
                        "proofforge_check_graph",
                        {
                            "operation": "triangle_cover_and_bridges",
                            "n": 6,
                            "edges": dumbbell,
                            "delete_edge": [2, 3],
                            "draft_sha256": draft_sha,
                            "claim_id": "L4",
                            "target_claim": {
                                "assumptions": ["connected", "vertex_triangle_cover"],
                                "conclusion": "bridgeless",
                            },
                        },
                    )
                    d1 = json.loads(r_d1.content[0].text)
                    self.assertEqual(d1["relation"], "refutes")
                    self.assertEqual(d1["result"]["bridges"], [[2, 3]])

                    r_d2 = await host.call_tool(
                        "proofforge_check_graph",
                        {
                            "operation": "triangle_cover_and_bridges",
                            "n": 6,
                            "edges": dumbbell + [[1, 4]],
                            "draft_sha256": draft_sha,
                            "claim_id": "L4",
                        },
                    )
                    d2 = json.loads(r_d2.content[0].text)
                    self.assertEqual(d2["relation"], "separates_conditions")
                    self.assertEqual(d2["result"]["bridges"], [])

                    # Verify old dumbbell evidence is stale against new graph's input_digest
                    r_stale = await host.call_tool(
                        "proofforge_verify_evidence",
                        {
                            "evidence_id": d1["evidence_id"],
                            "expected_input_digest": d2["input_digest"],
                        },
                    )
                    stale_data = json.loads(r_stale.content[0].text)
                    self.assertFalse(stale_data["valid"])
                    self.assertEqual(stale_data["error_code"], "STALE_DRAFT")

                    # Trace bipartite graph
                    r_tr = await host.call_tool(
                        "proofforge_trace_step",
                        {
                            "target": "T_no_bridge",
                            "claims": [
                                {"id": "P_V", "status": "assumed"},
                                {"id": "L3", "status": "valid"},
                                {"id": "P_E", "status": "refuted"},
                                {"id": "T_no_bridge", "status": "unverified"},
                            ],
                            "routes": [
                                {"id": "R_L4", "conclusion": "P_E", "requires": ["P_V"], "inference_status": "invalid"},
                                {"id": "R_main", "conclusion": "T_no_bridge", "requires": ["P_E", "L3"], "inference_status": "valid"},
                            ],
                        },
                    )
                    tr = json.loads(r_tr.content[0].text)
                    self.assertEqual(tr["result"]["target_proof_status"], "blocked")
                    self.assertIn("L3", tr["result"]["reusable_claims"])

                    # Case 2 (Case A): K6 star local vs global + scope mismatch + 32,768 enumeration
                    star = [
                        {"edge": [u, v], "color": 0 if 0 in (u, v) else 1}
                        for u, v in combinations(range(6), 2)
                    ]
                    r_a = await host.call_tool(
                        "proofforge_check_graph",
                        {
                            "operation": "count_monochromatic_triangles",
                            "n": 6,
                            "vertex": 0,
                            "coloring": star,
                            "claim_id": "S2",
                        },
                    )
                    a_data = json.loads(r_a.content[0].text)
                    self.assertEqual(a_data["result"]["vertex_monochromatic_count"], 0)
                    self.assertEqual(a_data["result"]["whole_graph_monochromatic_count"], 10)

                    r_scope = await host.call_tool(
                        "proofforge_verify_evidence",
                        {
                            "evidence_id": a_data["evidence_id"],
                            "expected_domain_kind": "k6_all_colorings",
                        },
                    )
                    self.assertEqual(json.loads(r_scope.content[0].text)["error_code"], "SCOPE_MISMATCH")

                    # Case 3 (Case C + budget): eval_exact
                    r_c = await host.call_tool(
                        "proofforge_eval_exact",
                        {
                            "target_claim": {"expected_bool": True},
                            "expr": {
                                "op": "gt",
                                "lhs": {"op": "pow", "base": {"rat": [19, 20]}, "exp": 10},
                                "rhs": {"rat": [1, 2]},
                            },
                        },
                    )
                    c_data = json.loads(r_c.content[0].text)
                    self.assertEqual(c_data["result"]["lhs"]["exact"], "6131066257801/10240000000000")
                    self.assertTrue(c_data["result"]["output"]["value"])

                    # Reload & verify ledger persists across plugin reload!
                    reload_res = await host.reload(loaded.plugin_id)
                    self.assertTrue(reload_res.ok)
                    r_after_reload = await host.call_tool(
                        "proofforge_verify_evidence",
                        {"evidence_id": d2["evidence_id"], "expected_input_digest": d2["input_digest"]},
                    )
                    self.assertTrue(json.loads(r_after_reload.content[0].text)["usable_as_evidence"])

                    # Clear ledger explicitly
                    r_clr = await host.call_tool("proofforge_clear_ledger", {})
                    self.assertTrue(json.loads(r_clr.content[0].text)["ok"])
                    r_after_clr = await host.call_tool(
                        "proofforge_verify_evidence",
                        {"evidence_id": d2["evidence_id"], "expected_input_digest": d2["input_digest"]},
                    )
                    self.assertFalse(json.loads(r_after_clr.content[0].text)["valid"])

                    unload_res = await host.unload(loaded.plugin_id)
                    self.assertTrue(unload_res.clean and unload_res.quiescent)

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
