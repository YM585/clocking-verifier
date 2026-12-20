import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

from clocking_verify.verifier import run_verification


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def completed(stdout: str):
    return subprocess.CompletedProcess(args=["simulated"], returncode=0, stdout=stdout, stderr="")


def make_bundle(base: Path, *, r10: bool) -> tuple[Path, str]:
    root = "TimeoutFixture"
    clocking = "import Clocking\n" * 85 if r10 else "namespace Clocking\ntheorem ok : True := by trivial\nend Clocking\n"
    files = {
        f"{root}/Clocking.lean": clocking.encode(),
        f"{root}/Clocking/.keep": b"",
        f"{root}/build_clean.py": b"# simulated build output is supplied by the unit test\n",
    }
    manifest_name = f"{root}/MANIFEST.sha256.json"
    manifest = {"files": {name: sha(data) for name, data in files.items()}}
    files[manifest_name] = json.dumps(manifest).encode()
    bundle = base / "fixture.zip"
    with ZipFile(bundle, "w", ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return bundle, sha(bundle.read_bytes())


class TimeoutBranchTests(unittest.TestCase):
    def args(self, base: Path, name: str, *, r10: bool = False):
        bundle, digest = make_bundle(base, r10=r10)
        return SimpleNamespace(
            bundle=bundle, expected_sha256=digest, output=base / name,
            lean_bin="/bin/true", expected_lean_version="4.36.0",
            profile="clocking-r10" if r10 else "generic",
            expected_modules=50 if r10 else 1,
            expected_audits=10 if r10 else 0,
            expected_imports=85 if r10 else 0,
            timeout_seconds=1,
        )

    def statuses(self, output: Path):
        evidence = json.loads((output / "evidence.json").read_text())
        return evidence["overall_status"], {c["check_id"]: c["status"] for c in evidence["checks"]}

    def test_lean_preflight_timeout_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            args = self.args(base, "out")
            with patch("clocking_verify.verifier.platform.platform", return_value="simulated"), patch("clocking_verify.verifier.subprocess.run",
                       side_effect=subprocess.TimeoutExpired(cmd=["lean"], timeout=30)):
                code = run_verification(args)
            overall, states = self.statuses(args.output)
            self.assertEqual(code, 3)
            self.assertEqual(overall, "inconclusive")
            self.assertEqual(states["environment.toolchain"], "inconclusive")
            self.assertEqual(states["lean.build"], "not_run")

    def test_build_path_probe_timeout_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            args = self.args(base, "out")
            effects = [completed("Lean (version 4.36.0, simulated)"),
                       subprocess.TimeoutExpired(cmd=["lean"], timeout=30)]
            with patch("clocking_verify.verifier.platform.platform", return_value="simulated"), patch("clocking_verify.verifier.subprocess.run", side_effect=effects):
                code = run_verification(args)
            overall, states = self.statuses(args.output)
            self.assertEqual(code, 3)
            self.assertEqual(overall, "inconclusive")
            self.assertEqual(states.get("environment.build_path_toolchain"), "inconclusive", states)
            self.assertEqual(states["lean.build"], "not_run")

    def test_paper_identifier_timeout_is_inconclusive(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            args = self.args(base, "out", r10=True)
            build_output = "MODULE_COUNT 50\nCLEAN_DIRECT_LEAN_ALL_PASS 50 modules\nCLEAN_T3_AUDITS_PASS 10 audits\n"
            effects = [completed("Lean (version 4.36.0, simulated)"),
                       completed("Lean (version 4.36.0, simulated)"),
                       completed(build_output),
                       subprocess.TimeoutExpired(cmd=["lean"], timeout=120)]
            with patch("clocking_verify.verifier.platform.platform", return_value="simulated"), patch("clocking_verify.verifier.subprocess.run", side_effect=effects):
                code = run_verification(args)
            overall, states = self.statuses(args.output)
            self.assertEqual(code, 3)
            self.assertEqual(overall, "inconclusive")
            self.assertEqual(states["lean.build"], "supports")
            self.assertEqual(states["lean.audits"], "supports")
            self.assertEqual(states["paper.identifiers"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
