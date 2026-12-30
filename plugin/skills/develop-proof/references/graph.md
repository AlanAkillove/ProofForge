# Dependency and revision checks

Paths in commands below start at the plugin root, three levels above this file's directory. Resolve project input paths separately. Run only the check relevant to the request.

- One graph. Run `python skills/build-proof-dag/scripts/validate_proof_dag.py GRAPH --changed ID`. Repeat the flag for additional changes. Inspect direct and transitive dependents. If validation fails, explain why impact cannot be established.
- Two revisions. Use `python scripts/review_revision.py --baseline OLD --project NEW` for ProofForge JSON directories with stable IDs. Check that the baseline comes from the intended revision and that the target matches the research question. Distinguish changed evidence from newly introduced assumptions.
- One lemma. Restate the exact node, identify dependencies actually used and record requests for missing premises. Keep an unsuccessful attempt open. Do not rewrite unrelated nodes.

Optional records are [the graph](../../../../skills/build-proof-dag/references/proof-dag-template.yaml) and [the lemma certificate](../../../../skills/prove-proof-node/references/lemma-certificate-template.yaml). A generated skeleton supplies no proof.
