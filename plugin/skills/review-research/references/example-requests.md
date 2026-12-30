# Minimal Example Requests

## 1. Anchor a model-copied draft (`index-proof`)
```json
{
  "schema_version": "1",
  "source_kind": "model_copy",
  "text": "S1 Every edge lies in a cycle.\nS2 Therefore G has no cut vertex.",
  "segments": [
    {"id": "S1", "start": 0, "end": 30, "quote": "S1 Every edge lies in a cycle."},
    {"id": "S2", "start": 31, "end": 63, "quote": "S2 Therefore G has no cut vertex."}
  ]
}
```
For a runtime-verified user file, set `"source_kind": "user_file"` and `"file_path": "/path/to/draft.txt"` (omit `"text"`).

## 2. Check a finite simple graph with explicit `target_claim` (`check-graph`)
Testing whether the bowtie graph ($K_3$ + $K_3$ sharing vertex 2) refutes "connected and every edge in a triangle $\Rightarrow$ cut-vertex-free":
```json
{
  "schema_version": "1",
  "operation": "triangle_cover_and_bridges",
  "n": 5,
  "edges": [[0,1],[1,2],[0,2],[2,3],[3,4],[2,4]],
  "delete_vertex": 2,
  "claim_id": "S2",
  "target_claim": {
    "assumptions": ["connected", "edge_triangle_cover"],
    "conclusion": "cut_vertex_free"
  }
}
```

## 3. Exact rational inequality (`eval-exact`)
Testing whether $(3/4)^3 < 1/2$:
```json
{
  "schema_version": "1",
  "claim_id": "S1_bound",
  "target_claim": {"expected_bool": true},
  "expr": {
    "op": "lt",
    "lhs": {"op": "pow", "base": {"rat": [3, 4]}, "exp": 3},
    "rhs": {"rat": [1, 2]}
  }
}
```

## 4. Bipartite dependency trace with missing material (`trace-step`)
```json
{
  "schema_version": "1",
  "target": "Main",
  "claims": [
    {"id": "L_ok", "status": "valid", "material_status": "provided"},
    {"id": "L_missing", "status": "unverified", "material_status": "missing"},
    {"id": "Main", "status": "unverified", "material_status": "provided"}
  ],
  "routes": [
    {"id": "R1", "conclusion": "Main", "requires": ["L_ok", "L_missing"], "inference_status": "valid"}
  ]
}
```
