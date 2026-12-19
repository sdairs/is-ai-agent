#!/usr/bin/env python3
"""Cross-language conformance runner for all 7 is-ai-agent implementations.

Runs the conformance driver for every selected language against:
  1. spec/conformance.json (all canonical cases + agent catalog)
  2. tests/harnesses/inventory/observed.json (real-world captured environments)

Asserts structural invariants on the reference implementation and exact JSON
behavioral parity across every other selected language.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ALL_LANGS = ("rust", "go", "js", "python", "java", "csharp", "cpp")


def dotnet_env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    env.setdefault("DOTNET_NOLOGO", "1")
    env.setdefault("DOTNET_SKIP_FIRST_TIME_EXPERIENCE", "1")
    return env


def resolve_tool(name: str, env: dict[str, str]) -> tuple[str, dict[str, str]]:
    """Find a CLI tool on PATH, with an fnm fallback for node/npm."""
    found = shutil.which(name, path=env.get("PATH"))
    if found:
        return found, env

    if name in ("node", "npm", "npx"):
        fnm_bin = Path.home() / ".local" / "share" / "fnm" / "aliases" / "default" / "bin"
        candidate = fnm_bin / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            new_env = dict(env)
            existing = new_env.get("PATH", "")
            new_env["PATH"] = f"{fnm_bin}{os.pathsep}{existing}" if existing else str(fnm_bin)
            return str(candidate), new_env

    raise FileNotFoundError(f"Required tool not found on PATH: {name}")


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path = ROOT,
    env: dict[str, str] | None = None,
    stdin_bytes: bytes | None = None,
    label: str = "",
) -> subprocess.CompletedProcess[bytes]:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        input=stdin_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        stderr_text = proc.stderr.decode("utf-8", errors="replace").strip()
        stdout_text = proc.stdout.decode("utf-8", errors="replace").strip()
        details = []
        if stderr_text:
            details.append(f"stderr:\n{stderr_text}")
        if stdout_text:
            details.append(f"stdout:\n{stdout_text[:2000]}")
        msg = f"{label or 'Command'} failed (exit {proc.returncode}): {' '.join(cmd)}"
        if details:
            msg += "\n" + "\n".join(details)
        raise RuntimeError(msg)
    return proc


def run_rust(payload: bytes, tmp: Path) -> bytes:
    rust_dir = tmp / "rust"
    src_dir = rust_dir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "src" / "lib.rs", src_dir / "lib.rs")
    shutil.copy2(ROOT / "src" / "generated.rs", src_dir / "generated.rs")

    rlib = rust_dir / "libis_ai_agent.rlib"
    driver_bin = rust_dir / "conformance_rust"

    run_cmd(
        [
            "rustc",
            "--edition=2024",
            "--crate-type=rlib",
            "--crate-name=is_ai_agent",
            "--cfg",
            'feature="std"',
            "-O",
            str(src_dir / "lib.rs"),
            "-o",
            str(rlib),
        ],
        label="rust build lib",
    )
    run_cmd(
        [
            "rustc",
            "--edition=2024",
            "-O",
            "--extern",
            f"is_ai_agent={rlib}",
            str(ROOT / "scripts" / "conformance_rust.rs"),
            "-o",
            str(driver_bin),
        ],
        label="rust build driver",
    )
    return run_cmd([str(driver_bin)], stdin_bytes=payload, label="rust driver").stdout


def run_go(payload: bytes, _tmp: Path) -> bytes:
    return run_cmd(
        ["go", "run", "./internal/conformance"],
        cwd=ROOT,
        stdin_bytes=payload,
        label="go driver",
    ).stdout


def run_js(payload: bytes, _tmp: Path) -> bytes:
    env = dict(os.environ)
    node_bin, env = resolve_tool("node", env)
    esm_entry = ROOT / "js" / "dist" / "esm" / "index.js"
    if not esm_entry.is_file():
        npm_bin, env = resolve_tool("npm", env)
        run_cmd([npm_bin, "run", "build"], cwd=ROOT / "js", env=env, label="js build")
    return run_cmd(
        [node_bin, str(ROOT / "js" / "test" / "conformance.mjs")],
        cwd=ROOT,
        env=env,
        stdin_bytes=payload,
        label="js driver",
    ).stdout


def run_python(payload: bytes, _tmp: Path) -> bytes:
    env = dict(os.environ)
    py_src = str(ROOT / "python" / "src")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{py_src}{os.pathsep}{existing}" if existing else py_src
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return run_cmd(
        [sys.executable, str(ROOT / "python" / "tests" / "conformance_driver.py")],
        cwd=ROOT,
        env=env,
        stdin_bytes=payload,
        label="python driver",
    ).stdout


def run_java(payload: bytes, tmp: Path) -> bytes:
    classes_dir = tmp / "java-classes"
    classes_dir.mkdir(parents=True, exist_ok=True)
    main_sources = sorted((ROOT / "java" / "src" / "main" / "java" / "io" / "github" / "sdairs" / "isaiagent").glob("*.java"))
    driver_src = ROOT / "java" / "src" / "test" / "java" / "io" / "github" / "sdairs" / "isaiagent" / "ConformanceDriver.java"
    run_cmd(
        [
            "javac",
            "--release",
            "17",
            "-d",
            str(classes_dir),
            *[str(p) for p in main_sources],
            str(driver_src),
        ],
        label="java compile",
    )
    return run_cmd(
        ["java", "-cp", str(classes_dir), "io.github.sdairs.isaiagent.ConformanceDriver"],
        stdin_bytes=payload,
        label="java driver",
    ).stdout


def run_csharp(payload: bytes, tmp: Path) -> bytes:
    out_dir = tmp / "csharp-conformance"
    artifacts_dir = tmp / "csharp-artifacts"
    empty_source = tmp / "csharp-empty-nuget"
    empty_source.mkdir(parents=True, exist_ok=True)
    csproj = ROOT / "csharp" / "tests" / "IsAiAgent.Conformance" / "IsAiAgent.Conformance.csproj"
    base_cmd = [
        "dotnet",
        "build",
        str(csproj),
        "-c",
        "Release",
        "-o",
        str(out_dir),
        "-p:UseArtifactsOutput=true",
        f"-p:ArtifactsPath={artifacts_dir}",
        "--nologo",
        "-v",
        "q",
    ]
    env = dotnet_env()
    try:
        run_cmd(base_cmd, cwd=ROOT, env=env, label="csharp build")
    except RuntimeError as exc:
        if "Unable to load the service index" not in str(exc):
            raise
        run_cmd(
            [*base_cmd, f"-p:RestoreSources={empty_source}"],
            cwd=ROOT,
            env=env,
            label="csharp build (offline)",
        )
    return run_cmd(
        ["dotnet", str(out_dir / "IsAiAgent.Conformance.dll")],
        env=env,
        stdin_bytes=payload,
        label="csharp driver",
    ).stdout


def run_cpp(payload: bytes, tmp: Path) -> bytes:
    binary = tmp / "cpp-conformance"
    run_cmd(
        [
            "c++",
            "-std=c++17",
            "-O2",
            "-I",
            str(ROOT / "cpp" / "include"),
            str(ROOT / "cpp" / "tests" / "conformance_driver.cpp"),
            "-o",
            str(binary),
        ],
        cwd=ROOT,
        label="cpp compile",
    )
    return run_cmd([str(binary)], stdin_bytes=payload, label="cpp driver").stdout


RUNNERS = {
    "rust": run_rust,
    "go": run_go,
    "js": run_js,
    "python": run_python,
    "java": run_java,
    "csharp": run_csharp,
    "cpp": run_cpp,
}


def load_workload(skip_observed: bool) -> tuple[list[dict[str, Any]], int, int, int]:
    rules = json.loads((ROOT / "spec" / "rules.json").read_text(encoding="utf-8"))
    expected_agents = len(rules["agents"])

    conformance = json.loads((ROOT / "spec" / "conformance.json").read_text(encoding="utf-8"))
    spec_cases = list(conformance["cases"])
    spec_count = len(spec_cases)

    observed_count = 0
    cases = list(spec_cases)
    if not skip_observed:
        observed_path = ROOT / "tests" / "harnesses" / "inventory" / "observed.json"
        observed = json.loads(observed_path.read_text(encoding="utf-8"))
        for harness_name in sorted(observed.keys()):
            env_map = observed[harness_name]
            cases.append(
                {
                    "id": f"observed:{harness_name}",
                    "kind": "explain",
                    "env": env_map,
                    "files": [],
                }
            )
            observed_count += 1

    return cases, spec_count, observed_count, expected_agents


def format_diff(expected: Any, actual: Any, ref_lang: str, other_lang: str, label: str) -> str:
    expected_lines = json.dumps(expected, indent=2, sort_keys=True, ensure_ascii=False).splitlines()
    actual_lines = json.dumps(actual, indent=2, sort_keys=True, ensure_ascii=False).splitlines()
    diff = difflib.unified_diff(
        expected_lines,
        actual_lines,
        fromfile=f"{ref_lang}:{label}",
        tofile=f"{other_lang}:{label}",
        lineterm="",
    )
    return "\n".join(diff)


def validate_reference(
    ref_lang: str,
    ref_data: dict[str, Any],
    cases: list[dict[str, Any]],
    expected_agents: int,
) -> list[str]:
    errors: list[str] = []
    agents = ref_data.get("agents")
    if not isinstance(agents, list):
        errors.append(f"[{ref_lang}] 'agents' is not a list")
    elif len(agents) != expected_agents:
        errors.append(
            f"[{ref_lang}] expected {expected_agents} agents from spec/rules.json, got {len(agents)}"
        )

    results = ref_data.get("results")
    if not isinstance(results, list):
        errors.append(f"[{ref_lang}] 'results' is not a list")
        return errors

    if len(results) != len(cases):
        errors.append(
            f"[{ref_lang}] expected {len(cases)} results, got {len(results)}"
        )
        return errors

    for idx, (case, res) in enumerate(zip(cases, results)):
        case_id = case["id"]
        if res.get("id") != case_id:
            errors.append(
                f"[{ref_lang}] result[{idx}] id mismatch: expected {case_id!r}, got {res.get('id')!r}"
            )
            continue

        if case["kind"] == "explain":
            detect = res.get("detect")
            detect_all = res.get("detect_all")
            is_agent = res.get("is_ai_agent")
            explain = res.get("explain")
            if not isinstance(explain, dict):
                errors.append(f"[{ref_lang}] case {case_id!r}: 'explain' is not an object")
                continue
            if explain.get("primary") != detect:
                errors.append(
                    f"[{ref_lang}] case {case_id!r}: invariant failed: explain.primary != detect"
                )
            if explain.get("matches") != detect_all:
                errors.append(
                    f"[{ref_lang}] case {case_id!r}: invariant failed: explain.matches != detect_all"
                )
            if is_agent != (detect is not None):
                errors.append(
                    f"[{ref_lang}] case {case_id!r}: invariant failed: is_ai_agent ({is_agent!r}) != (detect is not None)"
                )

    return errors


def compare_outputs(
    ref_lang: str,
    ref_data: dict[str, Any],
    other_lang: str,
    other_data: dict[str, Any],
    cases: list[dict[str, Any]],
) -> list[str]:
    failures: list[str] = []

    if ref_data.get("agents") != other_data.get("agents"):
        diff = format_diff(
            ref_data.get("agents"),
            other_data.get("agents"),
            ref_lang,
            other_lang,
            "agents",
        )
        failures.append(f"MISMATCH [{other_lang}] agents catalog differs from {ref_lang}:\n{diff}")

    ref_results = ref_data.get("results", [])
    other_results = other_data.get("results", [])
    if len(ref_results) != len(other_results):
        failures.append(
            f"MISMATCH [{other_lang}] result count {len(other_results)} != {ref_lang} count {len(ref_results)}"
        )
        return failures

    for idx, (case, expected, actual) in enumerate(zip(cases, ref_results, other_results)):
        if expected != actual:
            case_id = case["id"]
            diff = format_diff(expected, actual, ref_lang, other_lang, case_id)
            failures.append(f"MISMATCH [{other_lang}] case #{idx} ({case_id}):\n{diff}")

    return failures


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run cross-language conformance checks across all 7 is-ai-agent implementations."
    )
    parser.add_argument(
        "--lang",
        action="append",
        choices=ALL_LANGS,
        dest="langs",
        help="Language(s) to test (repeatable; defaults to all 7).",
    )
    parser.add_argument(
        "--skip-observed",
        action="store_true",
        help="Skip tests/harnesses/inventory/observed.json cases.",
    )
    parser.add_argument(
        "--reference",
        choices=ALL_LANGS,
        default=None,
        help="Reference language for cross-language diffing (default: rust).",
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=0,
        help="Max concurrent language drivers (default: 0 = all selected in parallel).",
    )
    args = parser.parse_args(argv)

    if args.jobs < 0:
        parser.error("--jobs must be >= 0")

    if args.langs:
        selected = list(dict.fromkeys(args.langs))
    else:
        selected = list(ALL_LANGS)

    if len(selected) == 1:
        if args.reference is not None and args.reference != selected[0]:
            parser.error(
                f"--reference {args.reference!r} must be among selected languages {selected}"
            )
        reference = selected[0]
    else:
        reference = args.reference if args.reference is not None else "rust"
        if reference not in selected:
            parser.error(
                f"--reference {reference!r} must be included in --lang {selected}"
            )

    args.selected = selected
    args.reference = reference
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cases, spec_count, observed_count, expected_agents = load_workload(args.skip_observed)

    request_payload = json.dumps(
        {"list_agents": True, "cases": cases},
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")

    outputs: dict[str, dict[str, Any]] = {}
    timings: dict[str, float] = {}

    def execute_lang(lang: str, tmp: Path) -> tuple[float, bytes]:
        start = time.monotonic()
        raw = RUNNERS[lang](request_payload, tmp)
        return time.monotonic() - start, raw

    max_workers = len(args.selected) if args.jobs == 0 else min(args.jobs, len(args.selected))
    wall_start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="is-ai-agent-conformance-") as tmp_str:
        tmp = Path(tmp_str)
        if max_workers <= 1:
            raw_results = {lang: execute_lang(lang, tmp) for lang in args.selected}
        else:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {lang: executor.submit(execute_lang, lang, tmp) for lang in args.selected}
                raw_results = {lang: futures[lang].result() for lang in args.selected}

        for lang in args.selected:
            elapsed, raw = raw_results[lang]
            timings[lang] = elapsed
            try:
                outputs[lang] = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError as exc:
                print(
                    f"ERROR [{lang}] driver produced invalid JSON: {exc}\n"
                    f"Output preview: {raw[:500]!r}",
                    file=sys.stderr,
                )
                return 1
    wall_elapsed = time.monotonic() - wall_start

    ref_lang = args.reference
    ref_errors = validate_reference(ref_lang, outputs[ref_lang], cases, expected_agents)
    if ref_errors:
        print(f"Reference validation failed for {ref_lang}:", file=sys.stderr)
        for err in ref_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    all_failures: list[str] = []
    for lang in args.selected:
        if lang == ref_lang:
            continue
        all_failures.extend(
            compare_outputs(ref_lang, outputs[ref_lang], lang, outputs[lang], cases)
        )

    if all_failures:
        for failure in all_failures:
            print(failure, file=sys.stderr)
        print(
            f"\nFAILED: {len(all_failures)} conformance mismatch(es) detected.",
            file=sys.stderr,
        )
        return 1

    # Print crisp summary table.
    print("Conformance summary")
    print(f"  Reference : {ref_lang}")
    print(f"  Agents    : {expected_agents}")
    print(f"  Spec cases: {spec_count}")
    print(f"  Observed  : {observed_count} ({'skipped' if args.skip_observed else 'included'})")
    print(f"  Total     : {len(cases)} cases")
    print()
    print(f"  {'Language':<10} {'Status':<8} {'Elapsed':>9}")
    print(f"  {'-' * 10} {'-' * 8} {'-' * 9}")
    sum_time = 0.0
    for lang in args.selected:
        t = timings[lang]
        sum_time += t
        status = "REF OK" if lang == ref_lang else "MATCH"
        print(f"  {lang:<10} {status:<8} {t:>8.2f}s")
    print(f"  {'-' * 10} {'-' * 8} {'-' * 9}")
    print(f"  {'wall':<10} {'PASS':<8} {wall_elapsed:>8.2f}s (sum {sum_time:.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
