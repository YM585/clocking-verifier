#!/usr/bin/env python3
"""Regression for the independent v0.1.0 counterexample: direct sorryAx must fail closed."""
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

    semantic_probe = args.output / "direct_sorry_ax_semantics.lean"
    semantic_probe.write_text(
        "theorem clocking_verify_direct_sorryAx_semantics : False := by\n"
        "  exact sorryAx False true\n"
        "#print axioms clocking_verify_direct_sorryAx_semantics\n"
    )
    semantic = subprocess.run([args.lean_bin, str(semantic_probe)], text=True, capture_output=True)
    (args.output / "semantic_audit.stdout.log").write_text(semantic.stdout)
    (args.output / "semantic_audit.stderr.log").write_text(semantic.stderr)
    semantic_ok = semantic.returncode == 0 and "sorryAx" in semantic.stdout

    files = read_zip(args.bundle)
    name = "T3_r10_20261219/source/Clocking/Basic.lean"
    files[name] += b"\ntheorem clocking_verify_direct_sorryAx : False := by\n  exact sorryAx False true\n"
    variant = args.output / "direct_sorry_ax.zip"
    digest = write_zip(variant, files)
    evidence_dir = args.output / "evidence"
    proc = subprocess.run([
        sys.executable, "-m", "clocking_verify", "verify", "--bundle", str(variant),
        "--expected-sha256", digest, "--output", str(evidence_dir),
        "--lean-bin", args.lean_bin,
    ], cwd=project, text=True, capture_output=True)
    evidence = json.loads((evidence_dir / "evidence.json").read_text())
    states = {c["check_id"]: c["status"] for c in evidence["checks"]}
    source_check = next(c for c in evidence["checks"] if c["check_id"] == "source.no_sorry_admit")
    assertions = {
        "independent_lean_audit_observes_sorryAx": semantic_ok,
        "direct_sorryAx_is_contradicted": states.get("source.no_sorry_admit") == "contradicts",
        "hit_records_sorryAx": any(h.get("token") == "sorryAx" for h in source_check["details"].get("hits", [])),
        "lean_build_itself_can_be_green": states.get("lean.build") == "supports",
        "overall_is_not_green": evidence["overall_status"] == "contradicts" and proc.returncode == 2,
    }
    report = {"assertions": assertions, "all_pass": all(assertions.values()),
              "variant_sha256": digest, "process_exit": proc.returncode,
              "evidence": str(evidence_dir), "stdout": proc.stdout, "stderr": proc.stderr}
    (args.output / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
