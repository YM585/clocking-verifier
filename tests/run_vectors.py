#!/usr/bin/env python3
"""Run real positive and negative vectors. A zero exit means the tests distinguished them correctly."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_zip(path: Path) -> dict[str, bytes]:
    with ZipFile(path) as zf:
        return {n: zf.read(n) for n in zf.namelist() if not n.endswith("/")}


def write_zip(path: Path, files: dict[str, bytes], refresh_manifest: bool = True) -> str:
    if refresh_manifest:
        manifest_name = next(n for n in files if n.endswith("MANIFEST.sha256.json"))
        manifest = json.loads(files[manifest_name])
        for rel in manifest["files"]:
            if rel not in files:
                raise ValueError(f"manifest member missing from variant: {rel}")
            manifest["files"][rel] = sha(files[rel])
        files[manifest_name] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    with ZipFile(path, "w", ZIP_DEFLATED) as zf:
        for name, data in sorted(files.items()):
            zf.writestr(name, data)
    return sha(path.read_bytes())


def break_basic(files: dict[str, bytes]) -> None:
    name = "T3_r10_20261219/source/Clocking/Basic.lean"
    files[name] += b"\ntheorem clocking_verify_broken : False := by\n  rfl\n"


def make_boundary(path: Path) -> str:
    root = "BoundarySmoke"
    files = {
        f"{root}/Clocking.lean": b"namespace Clocking\ntheorem green_build : True := by\n  trivial\nend Clocking\n",
        f"{root}/Clocking/.keep": b"",
        f"{root}/build_clean.py": b'''#!/usr/bin/env python3
import os, subprocess, sys
print("MODULE_COUNT 1", flush=True)
result = subprocess.run(["lean", "Clocking.lean"], capture_output=True, text=True)
print(result.stdout, end="")
print(result.stderr, end="", file=sys.stderr)
if result.returncode:
    sys.exit(result.returncode)
print("CLEAN_DIRECT_LEAN_ALL_PASS 1 modules", flush=True)
print("CLEAN_T3_AUDITS_PASS 0 audits", flush=True)
''',
    }
    manifest_name = f"{root}/MANIFEST.sha256.json"
    files[manifest_name] = b"{}"
    manifest = {"files": {name: sha(data) for name, data in files.items() if name != manifest_name}}
    files[manifest_name] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    return write_zip(path, files, refresh_manifest=False)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--lean-bin", required=True)
    p.add_argument("--wrong-lean-bin", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    project = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=False)
    bundles = args.output / "bundles"
    bundles.mkdir()
    original_hash = sha(args.bundle.read_bytes())
    variants = {"V0": (args.bundle, original_hash)}

    files = read_zip(args.bundle)
    break_basic(files)
    broken = bundles / "V1_broken_proof.zip"
    variants["V1"] = (broken, write_zip(broken, files))

    boundary = bundles / "V3_green_build_boundary.zip"
    variants["V3"] = (boundary, make_boundary(boundary))

    tampered = bundles / "V4_tampered.zip"
    files = read_zip(args.bundle)
    readme = "T3_r10_20261219/source/README.md"
    files[readme] += b"\nOne-byte-class integrity mutation for V4.\n"
    write_zip(tampered, files)
    # Deliberately authenticate the mutated bytes against the original release pin.
    variants["V4"] = (tampered, original_hash)

    files = read_zip(args.bundle)
    break_basic(files)
    log_name = "T3_r10_20261219/logs/clean_build_r10.log"
    files[log_name] = b"FORGED HISTORICAL LOG: ALL PASS\n"
    forged = bundles / "V5_forged_log_broken_source.zip"
    variants["V5"] = (forged, write_zip(forged, files))

    variants["V2"] = (args.bundle, original_hash)
    variants["V6"] = (args.bundle, original_hash)
    results = []

    def invoke(vector: str, extra: list[str]) -> dict:
        bundle, digest = variants[vector]
        output = args.output / vector
        cmd = [sys.executable, "-m", "clocking_verify", "verify", "--bundle", str(bundle),
               "--expected-sha256", digest, "--output", str(output)] + extra
        proc = subprocess.run(cmd, cwd=project, text=True, capture_output=True)
        evidence_path = output / "evidence.json"
        evidence = json.loads(evidence_path.read_text()) if evidence_path.is_file() else None
        return {"vector": vector, "command": cmd, "process_exit": proc.returncode,
                "stdout": proc.stdout, "stderr": proc.stderr, "evidence": evidence}

    results.append(invoke("V0", ["--lean-bin", args.lean_bin]))
    results.append(invoke("V1", ["--lean-bin", args.lean_bin]))
    results.append(invoke("V2", ["--lean-bin", str(args.output / "definitely-no-lean")]))
    results.append(invoke("V3", ["--lean-bin", args.lean_bin, "--profile", "generic",
                                   "--expected-modules", "1", "--expected-audits", "0",
                                   "--expected-imports", "0"]))
    results.append(invoke("V4", ["--lean-bin", args.lean_bin]))
    results.append(invoke("V5", ["--lean-bin", args.lean_bin]))
    results.append(invoke("V6", ["--lean-bin", args.wrong_lean_bin]))

    def states(item):
        if not item.get("evidence"):
            return {}
        return {c["check_id"]: c["status"] for c in item["evidence"]["checks"]}

    def state(vector: str, check_id: str):
        return states(by_id[vector]).get(check_id)

    assertions = []
    def require(vector: str, condition: bool, description: str):
        assertions.append({"vector": vector, "pass": bool(condition), "description": description})

    by_id = {r["vector"]: r for r in results}
    require("V0", by_id["V0"]["process_exit"] == 0 and by_id["V0"]["evidence"]["overall_status"] == "supports", "frozen bundle reproduces")
    require("V0", state("V0", "paper.identifiers") == "supports", "22 declaration probe passes")
    require("V1", by_id["V1"]["process_exit"] == 2 and state("V1", "lean.build") == "contradicts", "broken proof is contradicted")
    require("V2", by_id["V2"]["process_exit"] == 4 and state("V2", "lean.build") == "not_run", "missing Lean is not_run")
    require("V3", by_id["V3"]["process_exit"] == 0 and state("V3", "lean.build") == "supports", "small green build is locally supported")
    require("V3", all(state("V3", x) == "not_run" for x in ["scope.unrestricted_T1_T2_T3", "scope.classical_FLP_full_proof", "scope.L_EXT_truth_or_discharge"]), "green build does not discharge ecological boundaries")
    require("V4", by_id["V4"]["process_exit"] == 2 and state("V4", "artifact.integrity") == "contradicts", "external hash mismatch refuses release verification")
    require("V4", state("V4", "lean.build") == "not_run", "integrity failure stops build")
    require("V5", by_id["V5"]["process_exit"] == 2 and state("V5", "lean.build") == "contradicts", "forged historical log cannot hide broken source")
    require("V6", by_id["V6"]["process_exit"] == 2 and state("V6", "environment.toolchain") == "contradicts", "wrong Lean version is rejected")
    require("V6", state("V6", "lean.build") == "not_run", "wrong toolchain stops build")

    report = {"schema_version": "1.0", "bundle_sha256": original_hash,
              "results": results, "assertions": assertions,
              "all_pass": all(a["pass"] for a in assertions)}
    (args.output / "vector-results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    lines = ["# Tool 3 vector acceptance", "", f"All pass: **{report['all_pass']}**", "",
             "| Vector | Expected distinction | Pass |", "| --- | --- | --- |"]
    lines += [f"| {a['vector']} | {a['description']} | {a['pass']} |" for a in assertions]
    (args.output / "summary.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({"all_pass": report["all_pass"], "output": str(args.output)}, ensure_ascii=False))
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
