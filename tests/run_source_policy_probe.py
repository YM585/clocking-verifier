#!/usr/bin/env python3
"""Supplemental probe: a green Lean build must not hide sorry or an unexpected axiom."""
from pathlib import Path
import argparse
import json
import subprocess
import sys

from run_vectors import read_zip, write_zip


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--lean-bin", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    project = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=False)
    files = read_zip(args.bundle)
    name = "T3_r10_20261219/source/Clocking/Basic.lean"
    files[name] += b"\ntheorem clocking_verify_sorry : False := by\n  sorry\naxiom clocking_verify_unexpected : False\n"
    variant = args.output / "sorry_and_unexpected_axiom.zip"
    digest = write_zip(variant, files)
    evidence_dir = args.output / "evidence"
    proc = subprocess.run([
        sys.executable, "-m", "clocking_verify", "verify", "--bundle", str(variant),
        "--expected-sha256", digest, "--output", str(evidence_dir),
        "--lean-bin", args.lean_bin,
    ], cwd=project, text=True, capture_output=True)
    evidence = json.loads((evidence_dir / "evidence.json").read_text())
    states = {c["check_id"]: c["status"] for c in evidence["checks"]}
    assertions = {
        "sorry_is_contradicted": states.get("source.no_sorry_admit") == "contradicts",
        "unexpected_axiom_is_contradicted": states.get("source.explicit_axioms") == "contradicts",
        "lean_build_itself_can_be_green": states.get("lean.build") == "supports",
        "overall_is_not_green": evidence["overall_status"] == "contradicts" and proc.returncode == 2,
    }
    report = {"assertions": assertions, "all_pass": all(assertions.values()),
              "process_exit": proc.returncode, "evidence": str(evidence_dir),
              "stdout": proc.stdout, "stderr": proc.stderr}
    (args.output / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
