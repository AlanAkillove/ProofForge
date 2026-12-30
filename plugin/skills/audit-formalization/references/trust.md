# Lean evidence

For a trusted project record the revision, dependency lock and resolved toolchain. Build the relevant target, check that it includes the file in question and inspect the fully qualified declaration with `#check` and `#print axioms` in a scratch import. Trace any unexpected axiom to its source. Do not execute an unfamiliar build configuration without appropriate isolation.

The [static scanner](../../../../skills/audit-lean-project/scripts/scan_lean_project.py) may flag comments or miss transitive dependencies. Use it to locate candidates. A missing compiler or failed import leaves the relevant check unresolved.

For the bundled fixtures run `python scripts/audit_lean.py --fixture even-square` from the plugin root. See [the checklist](../../../../skills/audit-lean-project/references/lean-trust-checklist.md) for broader reviews.
