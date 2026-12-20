from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any
from zipfile import ZipFile, ZIP_DEFLATED

from . import __version__

SUPPORTS = "supports"
CONTRADICTS = "contradicts"
INCONCLUSIVE = "inconclusive"
NOT_RUN = "not_run"
EXIT = {SUPPORTS: 0, CONTRADICTS: 2, INCONCLUSIVE: 3, NOT_RUN: 4}

PAPER_IDENTIFIERS = [
    "Clocking.LExt.closed_underwriting_escape",
    "Clocking.LExt.no_global_underwriting_only_bad",
    "Clocking.LExt.no_local_underwriting_of_externalViolation",
    "Clocking.LExt.visible_violation_underwriting_escape",
    "Clocking.T1_imaging",
    "Clocking.T3Consensus.no_online_bounded_finality_twoParty",
    "Clocking.T3Consensus.no_online_twoParty_consensus",
    "Clocking.T3Consensus.twoPartySchedule",
    "Clocking.T3Core.minimal_external_input_necessity",
    "Clocking.T3Core.stepper_locality_is_vacuous",
    "Clocking.T3Core.t3_conditional_conclusion",
    "Clocking.ctJudge",
    "Clocking.ctJudge_acceptance_not_full_validity",
    "Clocking.ctStableAckProgress_of_reply_progress",
    "Clocking.ct_bounded_archivable_with_ctJudge",
    "Clocking.ct_bounded_decision_not_archivable",
    "Clocking.ct_eventual_weak_accuracy_not_bounded_decision",
    "Clocking.ct_t2_conditional_conclusion_roundRobin",
    "Clocking.ct_termination_of_eventual_weak_accuracy_of_delivery",
    "Clocking.ct_termination_of_figure6_delivery_roundRobin",
    "Clocking.figure6_uniform_agreement",
    "Clocking.observation_preserving_iff_same_code_same_observation",
]

SCOPE_BOUNDARIES = [
    ("scope.unrestricted_T1_T2_T3", "The package does not certify unrestricted ecological T1/T2/T3."),
    ("scope.classical_FLP_full_proof", "No classical FLP full proof is certified by this verifier."),
    ("scope.L_EXT_truth_or_discharge", "L_EXT remains an explicit, unproved ecological conjecture; no proved theorem is certified as discharging it."),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_lean_comments_and_strings(text: str) -> str:
    """Preserve newlines while masking comments and string contents for token scans."""
    out: list[str] = []
    i, n = 0, len(text)
    block_depth = 0
    in_string = False
    while i < n:
        two = text[i:i + 2]
        c = text[i]
        if block_depth:
            if two == "/-":
                out.extend("  ")
                block_depth += 1
                i += 2
            elif two == "-/":
                out.extend("  ")
                block_depth -= 1
                i += 2
            else:
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue
        if in_string:
            if c == "\\" and i + 1 < n:
                out.extend("  ")
                i += 2
            elif c == '"':
                out.append('"')
                in_string = False
                i += 1
            else:
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue
        if two == "--":
            end = text.find("\n", i)
            if end < 0:
                out.extend(" " * (n - i))
                break
            out.extend(" " * (end - i))
            i = end
        elif two == "/-":
            out.extend("  ")
            block_depth = 1
            i += 2
        elif c == '"':
            out.append('"')
            in_string = True
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def safe_extract(zip_path: Path, destination: Path) -> None:
    max_files, max_total, max_member = 10000, 512 * 1024 * 1024, 128 * 1024 * 1024
    with ZipFile(zip_path) as zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise ValueError("ZIP has too many entries")
        if sum(i.file_size for i in infos) > max_total:
            raise ValueError("ZIP uncompressed size exceeds limit")
        names = [i.filename for i in infos if not i.is_dir()]
        if len(names) != len(set(names)):
            raise ValueError("ZIP contains duplicate file paths")
        for info in infos:
            name = info.filename
            p = PurePosixPath(name)
            mode = info.external_attr >> 16
            if not name or "\\" in name or p.is_absolute() or ".." in p.parts:
                raise ValueError(f"unsafe ZIP path: {name!r}")
            if p.parts and ":" in p.parts[0]:
                raise ValueError(f"unsafe ZIP drive path: {name!r}")
            if stat.S_ISLNK(mode):
                raise ValueError(f"ZIP symlink refused: {name!r}")
            if info.file_size > max_member:
                raise ValueError(f"ZIP member too large: {name!r}")
        for info in infos:
            if info.is_dir():
                continue
            target = destination.joinpath(*PurePosixPath(info.filename).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)


def find_root(extracted: Path) -> Path:
    roots = [p.parent for p in extracted.rglob("Clocking.lean")
             if (p.parent / "Clocking").is_dir()]
    if len(roots) != 1:
        raise ValueError(f"expected exactly one Clocking root, found {len(roots)}")
    return roots[0]


def lean_sources(root: Path) -> list[Path]:
    """Audit every Lean source in the extracted root, not only the 50 build entries."""
    return sorted(p for p in root.rglob("*.lean") if ".clocking_verify" not in p.parts)


def overall_status(checks: list[dict[str, Any]]) -> str:
    required = [c["status"] for c in checks if c.get("required", True)]
    for state in (CONTRADICTS, INCONCLUSIVE, NOT_RUN):
        if state in required:
            return state
    return SUPPORTS if required else NOT_RUN


class Run:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.output: Path = args.output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        self.started_at = utc_now()
        self.checks: list[dict[str, Any]] = []
        self.commands: list[dict[str, Any]] = []
        self.stdout_parts: list[str] = []
        self.stderr_parts: list[str] = []
        self.environment: dict[str, Any] = {
            "python": sys.version,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "network_used_by_verifier": False,
        }
        self.source_hashes = {
            p.name: sha256_file(p) for p in sorted(Path(__file__).parent.glob("*.py"))
        }
        for check_id, reason in SCOPE_BOUNDARIES:
            self.add(check_id, NOT_RUN, reason, required=False, scope="ecological boundary")

    def add(self, check_id: str, status: str, reason: str, *, required: bool = True,
            scope: str = "artifact reproduction", **details: Any) -> None:
        self.checks.append({
            "check_id": check_id, "status": status, "scope": scope,
            "reason": reason, "required": required, "details": details,
        })

    def execute(self, display_command: list[str], actual_command: list[str], cwd: Path,
                env: dict[str, str], timeout: int) -> dict[str, Any]:
        record: dict[str, Any] = {
            "command": display_command, "cwd": "<BUNDLE_ROOT>",
            "started_at": utc_now(), "timeout_seconds": timeout,
        }
        try:
            result = subprocess.run(actual_command, cwd=cwd, env=env, text=True,
                                    capture_output=True, timeout=timeout)
            record.update({
                "finished_at": utc_now(), "exit_code": result.returncode,
                "stdout_sha256": sha256_bytes(result.stdout.encode()),
                "stderr_sha256": sha256_bytes(result.stderr.encode()),
            })
            self.stdout_parts.append(result.stdout)
            self.stderr_parts.append(result.stderr)
            record["stdout_excerpt"] = result.stdout[-4000:]
            record["stderr_excerpt"] = result.stderr[-4000:]
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""
            if isinstance(stdout, bytes):
                stdout = stdout.decode(errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")
            record.update({"finished_at": utc_now(), "exit_code": None, "timed_out": True})
            self.stdout_parts.append(stdout)
            self.stderr_parts.append(stderr)
            record["stdout_excerpt"] = stdout[-4000:]
            record["stderr_excerpt"] = stderr[-4000:]
        self.commands.append(record)
        return record

    def finish(self) -> int:
        status = overall_status(self.checks)
        stdout = "".join(self.stdout_parts)
        stderr = "".join(self.stderr_parts)
        (self.output / "stdout.log").write_text(stdout)
        (self.output / "stderr.log").write_text(stderr)
        (self.output / "commands.jsonl").write_text(
            "".join(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n" for c in self.commands)
        )
        self.environment["finished_at"] = utc_now()
        (self.output / "environment.json").write_text(
            json.dumps(self.environment, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        )
        evidence = {
            "schema_version": "1.0",
            "verifier": "clocking-verify",
            "verifier_version": __version__,
            "verifier_source_sha256": self.source_hashes,
            "started_at": self.started_at,
            "finished_at": utc_now(),
            "profile": self.args.profile,
            "bundle": self.args.bundle.name,
            "bundle_sha256": getattr(self, "actual_hash", None),
            "expected_sha256": self.args.expected_sha256,
            "overall_status": status,
            "overall_scope": "artifact integrity and explicitly listed reproduction checks only",
            "checks": self.checks,
            "logs": {
                "stdout_sha256": sha256_bytes(stdout.encode()),
                "stderr_sha256": sha256_bytes(stderr.encode()),
                "stderr_bytes": len(stderr.encode()),
            },
        }
        (self.output / "evidence.json").write_text(
            json.dumps(evidence, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        )
        lines = [
            "# Clocking verification summary", "",
            f"Overall reproduction status: **{status}**", "",
            "This verdict covers only artifact integrity and the listed checks. "
            "It does not certify unrestricted T1/T2/T3, classical FLP, or L-EXT.", "",
            "| Check | Status | Reason |", "| --- | --- | --- |",
        ]
        for c in self.checks:
            reason = str(c["reason"]).replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {c['check_id']} | {c['status']} | {reason} |")
        lines.extend(["", f"Process exit code: {EXIT[status]}", ""])
        (self.output / "summary.md").write_text("\n".join(lines))
        manifest: dict[str, str] = {}
        for p in sorted(self.output.iterdir()):
            if p.is_file() and p.name != "MANIFEST.sha256.json":
                manifest[p.name] = sha256_file(p)
        (self.output / "MANIFEST.sha256.json").write_text(
            json.dumps({"files": manifest}, indent=2, sort_keys=True) + "\n"
        )
        archive = self.output.with_name(self.output.name + ".zip")
        with ZipFile(archive, "w", ZIP_DEFLATED) as zf:
            for p in sorted(self.output.iterdir()):
                if p.is_file():
                    zf.write(p, arcname=f"{self.output.name}/{p.name}")
        print(f"OVERALL {status}")
        print(f"EVIDENCE {self.output}")
        print(f"ARCHIVE {archive}")
        return EXIT[status]


def verify_manifest(run: Run, root: Path, extracted: Path) -> bool:
    candidates = [root / "MANIFEST.sha256.json", root.parent / "MANIFEST.sha256.json"]
    path = next((p for p in candidates if p.is_file()), None)
    if path is None:
        run.add("package.manifest", CONTRADICTS, "MANIFEST.sha256.json is missing")
        return False
    try:
        data = json.loads(path.read_text())
        files = data["files"]
        assert isinstance(files, dict) and files
    except Exception as exc:
        run.add("package.manifest", CONTRADICTS, f"invalid manifest: {exc}")
        return False
    mismatches, missing = [], []
    base = extracted
    for rel, expected in files.items():
        target = (base / rel).resolve()
        try:
            target.relative_to(base.resolve())
        except ValueError:
            mismatches.append(rel)
            continue
        if not target.is_file():
            missing.append(rel)
        elif sha256_file(target) != expected:
            mismatches.append(rel)
    ok = not mismatches and not missing
    run.add("package.manifest", SUPPORTS if ok else CONTRADICTS,
            f"{len(files)} manifest entries checked; {len(mismatches)} mismatches; {len(missing)} missing",
            mismatches=mismatches, missing=missing)
    return ok


def scan_sources(run: Run, root: Path) -> bool:
    sorry_hits, axiom_decls, imports = [], [], []
    files = lean_sources(root)
    for path in files:
        raw = path.read_text()
        code = strip_lean_comments_and_strings(raw)
        rel = str(path.relative_to(root))
        for match in re.finditer(r"\b(sorry|admit|sorryAx)\b", code):
            sorry_hits.append({"file": rel, "line": code.count("\n", 0, match.start()) + 1,
                               "token": match.group(1)})
        for match in re.finditer(r"(?m)^\s*axiom\s+([A-Za-z0-9_']+)", code):
            axiom_decls.append({"file": rel, "name": match.group(1)})
        for line in raw.splitlines():
            match = re.match(r"^import\s+(\S+)\s*$", line)
            if match:
                imports.append({"file": rel, "module": match.group(1)})
    run.add("source.no_sorry_admit", SUPPORTS if not sorry_hits else CONTRADICTS,
            f"{len(sorry_hits)} actual sorry/admit/sorryAx tokens outside comments and strings",
            hits=sorry_hits)
    unexpected = [a for a in axiom_decls if not (a["file"] == "Clocking/Theorems.lean" and a["name"] == "L_EXT")]
    run.add("source.explicit_axioms", SUPPORTS if not unexpected else CONTRADICTS,
            "only Clocking/Theorems.lean:L_EXT is allowed by the r10 source policy" if run.args.profile == "clocking-r10" else "no unexpected explicit axioms",
            declarations=axiom_decls, unexpected=unexpected)
    external = [i for i in imports if i["module"] != "Clocking" and not i["module"].startswith("Clocking.")]
    expected_imports = run.args.expected_imports
    imports_ok = not external and (expected_imports is None or len(imports) == expected_imports)
    run.add("source.imports", SUPPORTS if imports_ok else CONTRADICTS,
            f"{len(imports)} imports; {len(external)} non-Clocking imports; expected={expected_imports}",
            external=external, actual_count=len(imports), expected_count=expected_imports)
    return imports_ok


def run_verification(args: argparse.Namespace) -> int:
    run = Run(args)
    bundle: Path = args.bundle.resolve()
    if not bundle.is_file():
        run.add("artifact.integrity", NOT_RUN, f"bundle not found: {bundle}")
        return run.finish()
    run.actual_hash = sha256_file(bundle)
    if run.actual_hash != args.expected_sha256:
        run.add("artifact.integrity", CONTRADICTS,
                "bundle SHA-256 differs from the independently supplied release hash",
                actual=run.actual_hash, expected=args.expected_sha256)
        run.add("lean.build", NOT_RUN, "refused: artifact integrity failed")
        run.add("lean.audits", NOT_RUN, "refused: artifact integrity failed")
        return run.finish()
    run.add("artifact.integrity", SUPPORTS, "bundle matches the independently supplied SHA-256")
    extracted = run.output / "extracted"
    try:
        safe_extract(bundle, extracted)
        root = find_root(extracted)
    except Exception as exc:
        run.add("package.safe_extract", CONTRADICTS, str(exc))
        run.add("lean.build", NOT_RUN, "refused: safe extraction or root discovery failed")
        run.add("lean.audits", NOT_RUN, "refused: safe extraction or root discovery failed")
        return run.finish()
    run.add("package.safe_extract", SUPPORTS, "safe extraction and unique Clocking root succeeded",
            root_name=root.name)
    if not verify_manifest(run, root, extracted):
        run.add("lean.build", NOT_RUN, "refused: internal manifest verification failed")
        run.add("lean.audits", NOT_RUN, "refused: internal manifest verification failed")
        return run.finish()
    old_olean = [str(p.relative_to(root)) for p in root.rglob("*.olean")]
    run.add("environment.clean", SUPPORTS if not old_olean else CONTRADICTS,
            f"{len(old_olean)} pre-existing .olean files", files=old_olean)
    if old_olean:
        run.add("lean.build", NOT_RUN, "refused: extraction was not clean")
        run.add("lean.audits", NOT_RUN, "refused: extraction was not clean")
        return run.finish()
    if not scan_sources(run, root):
        run.add("lean.build", NOT_RUN, "refused: import policy failed")
        run.add("lean.audits", NOT_RUN, "refused: import policy failed")
        return run.finish()

    lean_path = shutil.which(args.lean_bin)
    if not lean_path:
        run.add("environment.toolchain", NOT_RUN, f"Lean executable not found: {args.lean_bin}")
        run.add("lean.build", NOT_RUN, "Lean toolchain unavailable")
        run.add("lean.audits", NOT_RUN, "Lean toolchain unavailable")
        return run.finish()
    env = dict(os.environ)
    env["PATH"] = str(Path(lean_path).parent) + os.pathsep + env.get("PATH", "")
    env["LEAN_PATH"] = str(root / ".lake/build/lib/lean")
    # The signed r10 build script prepends elan's proxy directory. Pin the proxy
    # itself so preflight and every child compile use the same toolchain.
    env["ELAN_TOOLCHAIN"] = f"leanprover/lean4:v{args.expected_lean_version}"
    run.environment["elan_toolchain"] = env["ELAN_TOOLCHAIN"]
    version = run.execute(["lean", "--version"], [lean_path, "--version"], root, env, 30)
    version_text = version.get("stdout_excerpt", "") + version.get("stderr_excerpt", "")
    match = re.search(r"version\s+(\d+\.\d+\.\d+)", version_text)
    actual_version = match.group(1) if match else None
    run.environment["lean_version"] = actual_version
    run.environment["lean_version_output"] = version_text.strip()
    version_ok = version.get("exit_code") == 0 and actual_version == args.expected_lean_version
    if version_ok:
        version_state = SUPPORTS
    elif version.get("timed_out"):
        version_state = INCONCLUSIVE
    elif actual_version is not None and actual_version != args.expected_lean_version:
        version_state = CONTRADICTS
    else:
        version_state = INCONCLUSIVE
    version_reason = ("Lean version probe timed out" if version.get("timed_out") else
                      f"expected Lean {args.expected_lean_version}; observed {actual_version or 'unrecognized or incomplete output'}")
    run.add("environment.toolchain", version_state, version_reason)
    if not version_ok:
        run.add("lean.build", NOT_RUN, "refused: required Lean version was not established")
        run.add("lean.audits", NOT_RUN, "refused: required Lean version was not established")
        return run.finish()

    # Reproduce the signed script's PATH rewrite and verify the child `lean`
    # resolution as well, rather than assuming the preflight binary is reused.
    build_path_env = dict(env)
    build_path_env["PATH"] = "/home/user/.elan/bin:" + build_path_env.get("PATH", "")
    child_lean = shutil.which("lean", path=build_path_env["PATH"])
    child_version = run.execute(["lean", "--version", "(build PATH probe)"],
                                [child_lean or "lean", "--version"], root, build_path_env, 30)
    child_text = child_version.get("stdout_excerpt", "") + child_version.get("stderr_excerpt", "")
    child_match = re.search(r"version\s+(\d+\.\d+\.\d+)", child_text)
    child_observed = child_match.group(1) if child_match else None
    child_ok = child_version.get("exit_code") == 0 and child_observed == args.expected_lean_version
    if child_ok:
        child_state = SUPPORTS
    elif child_version.get("timed_out"):
        child_state = INCONCLUSIVE
    elif child_observed is not None and child_observed != args.expected_lean_version:
        child_state = CONTRADICTS
    else:
        child_state = INCONCLUSIVE
    child_reason = ("build PATH Lean version probe timed out" if child_version.get("timed_out") else
                    f"Lean resolved after the signed script's PATH rewrite: {child_observed or 'unrecognized or incomplete output'}")
    run.add("environment.build_path_toolchain", child_state, child_reason)
    if not child_ok:
        run.add("lean.build", NOT_RUN, "refused: build PATH did not establish the required Lean version")
        run.add("lean.audits", NOT_RUN, "refused: build PATH did not establish the required Lean version")
        return run.finish()

    build_script = root / "build_clean.py"
    if not build_script.is_file():
        build_script = root.parent / "build_clean.py"
    if not build_script.is_file():
        run.add("lean.build", CONTRADICTS, "build_clean.py not found at the Clocking root or its parent")
        run.add("lean.audits", NOT_RUN, "build script unavailable")
        return run.finish()
    build_display = "build_clean.py" if build_script.parent == root else "../build_clean.py"
    build = run.execute(["python3", build_display], [sys.executable, str(build_script)],
                        root, env, args.timeout_seconds)
    output = build.get("stdout_excerpt", "")
    # Read the complete log, not only the excerpt retained in commands.jsonl.
    output = run.stdout_parts[-1] if run.stdout_parts else output
    module_counts = [int(x) for x in re.findall(r"MODULE_COUNT\s+(\d+)", output)]
    built_counts = [int(x) for x in re.findall(r"CLEAN_DIRECT_LEAN_ALL_PASS\s+(\d+)\s+modules", output)]
    audit_counts = [int(x) for x in re.findall(r"CLEAN_T3_AUDITS_PASS\s+(\d+)\s+audits", output)]
    build_returned = build.get("exit_code") is not None
    build_completed = bool(built_counts)
    build_counts_ok = ((args.expected_modules is None or
                        (module_counts and module_counts[-1] == args.expected_modules and
                         built_counts and built_counts[-1] == args.expected_modules)))
    if build.get("timed_out"):
        build_state, build_reason = INCONCLUSIVE, "build timed out"
    elif build_completed and build_counts_ok:
        build_state, build_reason = SUPPORTS, f"direct Lean build completed: {built_counts[-1]} modules"
    elif build_returned:
        build_state, build_reason = CONTRADICTS, f"build failed or count mismatch; exit={build.get('exit_code')}; built={built_counts}; expected={args.expected_modules}"
    else:
        build_state, build_reason = INCONCLUSIVE, "build outcome unavailable"
    run.add("lean.build", build_state, build_reason,
            module_count_observed=module_counts[-1] if module_counts else None,
            modules_built=built_counts[-1] if built_counts else None,
            expected_modules=args.expected_modules)

    if build_state == SUPPORTS and build.get("exit_code") == 0 and audit_counts:
        audit_counts_ok = args.expected_audits is None or audit_counts[-1] == args.expected_audits
        run.add("lean.audits", SUPPORTS if audit_counts_ok else CONTRADICTS,
                f"audit completion marker observed: {audit_counts[-1]}; expected={args.expected_audits}",
                actual_count=audit_counts[-1], expected_count=args.expected_audits)
    elif build.get("timed_out"):
        run.add("lean.audits", INCONCLUSIVE, "audit outcome unavailable after timeout")
    elif build_state == SUPPORTS:
        run.add("lean.audits", CONTRADICTS, f"build returned {build.get('exit_code')} without the required audit completion marker")
    else:
        run.add("lean.audits", NOT_RUN, "audit stage not reached after build failure")

    if args.profile == "clocking-r10":
        if build_state != SUPPORTS:
            run.add("paper.identifiers", NOT_RUN, "22 declaration checks require a successful build")
        else:
            probe_dir = root / ".clocking_verify"
            probe_dir.mkdir(exist_ok=True)
            probe = probe_dir / "PaperIdentifiers.lean"
            probe.write_text("import Clocking\n\n" + "\n".join(f"#check {x}" for x in PAPER_IDENTIFIERS) + "\n")
            result = run.execute(["lean", ".clocking_verify/PaperIdentifiers.lean"],
                                 [lean_path, ".clocking_verify/PaperIdentifiers.lean"], root, env, 120)
            if result.get("timed_out"):
                probe_state, probe_reason = INCONCLUSIVE, "22-declaration probe timed out"
            elif result.get("exit_code") == 0:
                probe_state = SUPPORTS
                probe_reason = "22 actual declarations checked; Clocking.LExt is documented separately as a namespace prefix"
            elif result.get("exit_code") is None:
                probe_state, probe_reason = INCONCLUSIVE, "22-declaration probe returned no decisive exit code"
            else:
                probe_state, probe_reason = CONTRADICTS, "22-declaration probe ran and failed"
            run.add("paper.identifiers", probe_state, probe_reason,
                    declaration_count=len(PAPER_IDENTIFIERS), namespace_prefix="Clocking.LExt")
    return run.finish()


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="clocking-verify")
    sub = p.add_subparsers(dest="command", required=True)
    v = sub.add_parser("verify", help="verify a ZIP against an independently supplied release hash")
    v.add_argument("--bundle", type=Path, required=True)
    v.add_argument("--expected-sha256", type=str, required=True)
    v.add_argument("--output", type=Path, required=True)
    v.add_argument("--lean-bin", default="lean", help="Lean executable or absolute path; default: PATH lookup")
    v.add_argument("--expected-lean-version", default="4.36.0")
    v.add_argument("--profile", choices=["clocking-r10", "generic"], default="clocking-r10")
    v.add_argument("--expected-modules", type=int)
    v.add_argument("--expected-audits", type=int)
    v.add_argument("--expected-imports", type=int)
    v.add_argument("--timeout-seconds", type=int, default=900)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command != "verify":
        return 3
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.expected_sha256):
        raise SystemExit("--expected-sha256 must be a 64-character hexadecimal SHA-256")
    args.expected_sha256 = args.expected_sha256.lower()
    if args.output.exists():
        raise SystemExit("--output must not already exist; choose a fresh evidence directory")
    if args.output.resolve() == args.bundle.resolve().parent:
        raise SystemExit("--output must be a new directory, not the bundle parent")
    if args.profile == "clocking-r10":
        args.expected_modules = 50 if args.expected_modules is None else args.expected_modules
        args.expected_audits = 10 if args.expected_audits is None else args.expected_audits
        args.expected_imports = 85 if args.expected_imports is None else args.expected_imports
    if args.timeout_seconds < 1:
        raise SystemExit("--timeout-seconds must be positive")
    return run_verification(args)


if __name__ == "__main__":
    raise SystemExit(main())
