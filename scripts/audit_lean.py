"""Build and audit the reviewed ProofForge fixtures in a fresh directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/even-square/lean"
PIN = "leanprover/lean4:v4.32.0"
ALLOWED = frozenset({"propext", "Classical.choice", "Quot.sound"})
TARGETS = {
    "even-square": {
        "even_square": "∀ n : Int, (∃ k : Int, n = 2 * k) → ∃ m : Int, n * n = 2 * m"
    },
    "lean-bad": {"bad_release_theorem": "True", "suspicious_theorem": "False"},
    "triangle-bridge": {
        "no_bridge_of_triangle_cover": (
            "∀ {V : Type} (G : SimpleGraph V), Connected G → "
            "(∀ u v : V, G.Adj u v → ∃ w : V, G.Adj u w ∧ G.Adj v w) → "
            "∀ u v : V, G.Adj u v → Connected (deleteEdge G u v)"
        )
    },
}


def inspect_axioms(output, name):
    """Only accept a single recognized, complete Lean response per declaration."""
    prefix = f"'{name}' "
    lines = [s.strip() for s in output.splitlines() if s.strip().startswith(prefix)]
    if len(lines) != 1:
        return {"status": "UNKNOWN", "reason": "MISSING_OR_AMBIGUOUS_OUTPUT"}
    answer = lines[0][len(prefix):]
    match = re.fullmatch(r"depends on axioms: \[([^\]]+)\]", answer)
    if answer == "does not depend on any axioms":
        axioms = []
    elif match:
        axioms = sorted(part.strip() for part in match[1].split(","))
    else:
        return {"status": "UNKNOWN", "reason": "UNRECOGNIZED_OUTPUT"}
    rejected = sorted(set(axioms) - ALLOWED)
    return dict(status="FAIL" if rejected else "PASS", axioms=axioms, rejected=rejected)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(directory, fixture):
    files = {name: (PROJECT / name).read_bytes()
             for name in ("lean-toolchain", "lakefile.lean", "lake-manifest.json")}
    sources = {
        "even-square": PROJECT / "Statements.lean",
        "lean-bad": ROOT / "examples/lean-bad/Bad.lean",
        "triangle-bridge": ROOT / "examples/triangle-bridge/Statements.lean",
    }
    source = sources[fixture]
    files["Statements.lean"] = source.read_bytes()
    commands = ["import Statements"]
    for name, expected in TARGETS[fixture].items():
        commands.extend([f"example : {expected} := {name}", f"#print axioms {name}"])
    files["Audit.lean"] = ("\n".join(commands) + "\n").encode()
    for name, data in files.items():
        (directory / name).write_bytes(data)
    return {"source": source.relative_to(ROOT).as_posix(),
            "sha256": {name: digest(data) for name, data in files.items()}}


def audit(fixture, bin_dir=None, timeout=120):
    report = dict(scope="lean-fixture", fixture=fixture, status="UNKNOWN",
                  targets=TARGETS[fixture], allowed_axioms=sorted(ALLOWED),
                  release_eligible=False, steps=[], toolchain=PIN)
    env = os.environ.copy()
    for name in ("LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT", "ELAN_TOOLCHAIN"):
        env.pop(name, None)
    if bin_dir:
        env["PATH"] = str(bin_dir.resolve()) + os.pathsep + env.get("PATH", "")
        binary = bin_dir.resolve() / ("lake.exe" if os.name == "nt" else "lake")
        lake = str(binary) if binary.is_file() else None
    else:
        lake = shutil.which("lake")
    if not lake:
        return dict(report, reason="LAKE_NOT_FOUND"), 2
    with tempfile.TemporaryDirectory(prefix="proofforge-") as tmp:
        directory = Path(tmp)
        report.update(prepare(directory, fixture))
        if (directory / "lean-toolchain").read_text().strip() != PIN:
            return dict(report, reason="PIN_MISMATCH"), 2
        for stage, args in [
            ("lake", ["--version"]),
            ("lean", ["env", "lean", "--version"]),
            ("build", ["build"]),
            ("declaration", ["env", "lean", "Audit.lean"]),
        ]:
            try:
                proc = subprocess.run([lake, *args], cwd=directory, env=env,
                                      encoding="utf-8", errors="replace", timeout=timeout,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            except subprocess.TimeoutExpired:
                return dict(report, status="ERROR", stage=stage, reason="TIMEOUT"), 3
            output = proc.stdout.replace(str(directory), "<build>")
            report["steps"].append(dict(stage=stage, exit_code=proc.returncode,
                                        output=output[-3000:]))
            if proc.returncode:
                if stage in ("lake", "lean"):
                    return dict(report, reason="TOOLCHAIN_UNAVAILABLE"), 2
                return dict(report, status="FAIL", reason=stage.upper() + "_FAILED"), 1
            if stage == "lean" and not re.search(r"Lean \(version 4\.32\.0,", output):
                return dict(report, reason="VERSION_MISMATCH"), 2
        checks = {name: inspect_axioms(output, name) for name in TARGETS[fixture]}
        statuses = {item["status"] for item in checks.values()}
        status = "FAIL" if "FAIL" in statuses else "UNKNOWN" if "UNKNOWN" in statuses else "PASS"
        return dict(report, declarations=checks, status=status), {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[status]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", choices=TARGETS, default="even-square")
    parser.add_argument("--bin-dir", type=Path, help="Directory containing lake and lean")
    args = parser.parse_args()
    try:
        report, code = audit(args.fixture, args.bin_dir)
    except OSError as exc:
        report = dict(status="ERROR", reason=type(exc).__name__, release_eligible=False)
        code = 3
    print(json.dumps(report, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
