# Record correspondence

Use [the mapping template](../../../../skills/formalize-math-statement/references/formalization-map-template.yaml) for symbols and clauses and [the trace template](../../../../skills/formalize-proof-dag/references/lean-trace-template.yaml) for node IDs and declarations.

From the plugin root, check the mapping with `python skills/formalize-math-statement/scripts/check_formalization_map.py MAP`. For an implementation use `python skills/formalize-proof-dag/scripts/check_lean_trace.py GRAPH MAP LEAN_PATH`. Inspect the actual theorem type and build separately. The trace checker may find a name in a comment.
