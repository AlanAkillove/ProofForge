"""Build the pinned Theta library and check source mutations without editing it."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from . import theta as t


def verify(repo):
    env = {k:v for k,v in os.environ.items() if k.upper() != "DEEPSEEK_API_KEY"}

    def run(*cmd, check=True):
        return subprocess.run(cmd, cwd=repo, env=env, encoding="utf8", errors="replace",
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=check)

    if run("git", "rev-parse", "HEAD").stdout.strip() != t.REV:
        raise RuntimeError("Expected " + t.REV)
    run("git", "diff", "--exit-code", "HEAD", "--")
    version = run("lake", "env", "lean", "--version").stdout.strip()
    if "version 4.31.0," not in version:
        raise RuntimeError(version)
    print(version, flush=True)
    subprocess.run(["lake", "build", "+ThetaNNNOne:olean"], cwd=repo, env=env, check=True)
    card = t.read_module(repo, "ThetaCographicCard")
    original = t.excerpt(card, "theorem N_indep_of_connected", "\n\n/--")
    bridge = t.excerpt(card, "theorem connectedAfterDelete_iff_N_indep", "\n\n/--")
    print("Pinned root built", t.REV, flush=True)
    with tempfile.TemporaryDirectory(dir=repo, prefix="ThetaCheck") as folder:
        path = Path(folder)/"Probe.lean"

        def compile_source(label, source, negative=False):
            path.write_text(source, encoding="utf8")
            result = run("lake", "env", "lean", str(path.relative_to(repo)), check=False)
            errors = [line for line in result.stdout.splitlines() if "error" in line.lower()]
            if negative:
                if (result.returncode != 1 or len(errors) != 1 or
                        "ncard_le_three_of_connected" not in errors[0] or
                        "Unknown identifier" not in errors[0]):
                    raise RuntimeError(result.stdout)
                print(label, errors[0], flush=True)
            elif result.returncode:
                raise RuntimeError(result.stdout)
            else:
                print(label, "ok", flush=True)

        transfer = t.read_module(repo, "WhitneyTransfer")
        old = t.excerpt(transfer, "private theorem defectOf_pred", "\n\nprivate theorem defectOf_succ")
        # All four pilot answers supplied the same two tactics.
        replacement = old.split(" := by", 1)[0] + " := by\n  unfold defectOf\n  omega"
        compile_source("WhitneyTransfer repair", transfer.replace(old, replacement))

        documented = t.excerpt(card, "/-- Cographic characterisation of", "\n\n/--")
        compile_source("equivalence removed", card.replace(documented, ""))
        for case, bound in t.PAIR.items():
            reduced = t.variant(card, case)
            compile_source(case + " classification", reduced)
            marker = "theorem graphicTheta_logConcavity_classification"
            restored = reduced.replace(marker, original + "\n\n" + bridge + "\n\n" + marker)
            compile_source(case + " reconstruction", restored, negative=not bound)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    verify(args.source.resolve())
