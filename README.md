<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/forge-dark.svg">
  <img src="assets/forge-light.svg" alt="ProofForge · K6" width="100%">
</picture>

# ProofForge

[简体中文](README.zh-CN.md)

ProofForge helps you review revisions to a mathematical proof. It compares a claim with the original question, traces which steps rely on changed evidence, and can rerun a calculation to check a counterexample. You can run the Python tools offline or use them with Codex.

## How many triangles are guaranteed?

Connect every pair of six points and color each edge red or blue. A triangle is *monochromatic* if all three edges are the same color. How many monochromatic triangles must every coloring contain?

The answer is **two**. The drawing above shows a coloring with exactly two, both sharing the vertical edge in the middle. Solid and dashed lines represent the two colors. This rules out a guarantee of three. How do we know we can always find two?

There are 15 edges, each with two possible colors. That gives us 2¹⁵ = 32,768 colorings, few enough to check them all.

Run these commands from the repository root with Python 3.10 or later.

~~~sh
python -m pip install -r requirements-dev.txt
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

Look for `minimum` in the output. It gives the smallest number of monochromatic triangles found across all the colorings. Change both occurrences of `k6-2` to `k6-3` and run the second command again. This time, 1,760 colorings fall short of three. A separate checker verifies [one of them](tests/candidate.json), and the command exits with code 1 to signal that the claim is false.

Now suppose the original question asked for *one* triangle and a revision claims *two*. The stronger claim happens to be true, but a program that stops at the first triangle cannot establish it. ProofForge flags the change so you can decide whether to check the stronger claim. [Try all three cases](docs/claim-review.md).

## Which parts of a proof need another look?

In the [revision example](docs/revision-review.md), the main theorem `T0` relies on a computation called `C1`. If someone replaces the file containing the result, ProofForge highlights the path `C1 → T0`. You can see what changed even if a fresh calculation gives the same answer. Lemmas that never used the file can keep their earlier reviews.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/flow-en-dark.svg">
  <img src="assets/flow-en-light.svg" alt="Revision review and separate Lean audit" width="100%">
</picture>

To compare two versions, record the lemmas, computations and theorem in a JSON graph. Give each step the same ID in both versions and list the steps it relies on. Check that the assumptions and goal in the file match the mathematics you intended.

### How much needs reviewing?

We built 12 test cases around a five-node proof graph. One case leaves the original intact. The other 11 change an assumption, replace evidence or edit another part of the proof. Reviewing all five nodes after every change would take **55 node reviews**. Following the dependencies flagged **15** in total, matching the expected set in each case.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/review-dark.svg">
  <img src="assets/review-light.svg" alt="55 → 15" width="100%">
</picture>

The [full results](evaluation/results.json) include six separate tests of mathematical claims. To reproduce the evaluation and run the unit tests, use the following commands.

~~~sh
python evaluation/run.py
python -m unittest discover -s tests
~~~

## Checking a proof in Lean

One example proves that the square of an even integer is even. With Lean 4.32.0 installed, run the following command to check the type of the theorem and see which axioms its proof depends on.

~~~sh
python scripts/audit_lean.py --fixture even-square
~~~

The [second example](docs/lean-audit.md) shows why this matters. Both declarations compile, even though one leaves a proof unfinished with `sorry` and the other assumes `False` as an axiom. The report identifies the dependencies as `sorryAx` and `magic`, respectively. Run these examples from a trusted checkout because Lean and Lake can execute code.

## Using ProofForge with Codex

The plugin includes [14 skills](docs/mvp-usage.md) for tasks such as defining a problem, looking for counterexamples and reviewing proofs. If your Codex CLI supports local marketplaces, run these commands from a clean checkout. The plugin packages the whole directory, so keep virtual environments and private files outside it.

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

Start a new task and try asking Codex, “Use `$build-proof-dag` to inspect the Ramsey example. If the result of computation C1 changes, which conclusions should I revisit?”

---

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Support](SUPPORT.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
