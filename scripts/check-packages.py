#!/usr/bin/env python3
"""Archive contents and zero-dependency hygiene checks across all 7 languages."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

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
    label: str = "",
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        msg = f"{label or 'Command'} failed (exit {proc.returncode}): {' '.join(cmd)}"
        if proc.stderr.strip():
            msg += f"\nstderr:\n{proc.stderr.strip()}"
        if proc.stdout.strip():
            msg += f"\nstdout:\n{proc.stdout.strip()[:2000]}"
        raise RuntimeError(msg)
    return proc


def check_rust(_tmp: Path, *, allow_dirty: bool) -> str:
    cmd = [sys.executable, str(ROOT / ".github" / "scripts" / "check-package.py")]
    if allow_dirty:
        cmd.append("--allow-dirty")
    res = run_cmd(cmd, cwd=ROOT, label="rust check-package")
    line = res.stdout.strip().splitlines()[-1] if res.stdout.strip() else "ok"
    return line


def check_go(_tmp: Path, **_kwargs) -> str:
    go_mod = (ROOT / "go.mod").read_text(encoding="utf-8")
    for raw_line in go_mod.splitlines():
        line = raw_line.split("//", 1)[0].strip()
        if line == "require" or line.startswith("require ") or line.startswith("require("):
            raise RuntimeError(f"go.mod must have zero require directives, found: {raw_line!r}")

    if (ROOT / "go.sum").exists():
        raise RuntimeError("go.sum must not exist for a zero-dependency Go module")

    go_files = sorted(ROOT.glob("*.go"))
    if (ROOT / "internal").is_dir():
        go_files.extend(sorted((ROOT / "internal").rglob("*.go")))
    if not go_files:
        raise RuntimeError("No Go source files found")

    fmt_res = run_cmd(["gofmt", "-l", *[str(p) for p in go_files]], cwd=ROOT, label="gofmt")
    unformatted = [line.strip() for line in fmt_res.stdout.splitlines() if line.strip()]
    if unformatted:
        raise RuntimeError(f"Unformatted Go files: {unformatted}")

    run_cmd(["go", "vet", "./..."], cwd=ROOT, label="go vet")
    return f"0 dependencies, no go.sum, gofmt clean ({len(go_files)} files), go vet OK"


def check_js(_tmp: Path, **_kwargs) -> str:
    env = dict(os.environ)
    npm_bin, env = resolve_tool("npm", env)
    _, env = resolve_tool("node", env)

    pkg_json = json.loads((ROOT / "js" / "package.json").read_text(encoding="utf-8"))
    deps = pkg_json.get("dependencies") or {}
    if deps:
        raise RuntimeError(f"js/package.json must have zero runtime dependencies, found: {deps}")

    esm_entry = ROOT / "js" / "dist" / "esm" / "index.js"
    cjs_entry = ROOT / "js" / "dist" / "cjs" / "index.js"
    if not (esm_entry.is_file() and cjs_entry.is_file()):
        run_cmd([npm_bin, "run", "build"], cwd=ROOT / "js", env=env, label="js build")

    pack_res = run_cmd(
        [npm_bin, "pack", "--dry-run", "--json"],
        cwd=ROOT / "js",
        env=env,
        label="npm pack --dry-run",
    )
    pack_data = json.loads(pack_res.stdout)
    if not isinstance(pack_data, list) or not pack_data:
        raise RuntimeError(f"Unexpected npm pack JSON output: {pack_res.stdout[:500]}")

    files = {entry["path"] for entry in pack_data[0]["files"]}
    allowed_exact = {"package.json", "README.md", "LICENSE-MIT", "LICENSE-APACHE"}
    required = {
        "package.json",
        "README.md",
        "LICENSE-MIT",
        "LICENSE-APACHE",
        "dist/esm/index.js",
        "dist/esm/index.d.ts",
        "dist/cjs/index.js",
        "dist/cjs/index.d.ts",
        "dist/cjs/package.json",
    }

    missing = required - files
    if missing:
        raise RuntimeError(f"npm pack missing required files: {sorted(missing)}")

    disallowed = []
    for path in sorted(files):
        if path in allowed_exact:
            continue
        if path.startswith("dist/esm/") or path.startswith("dist/cjs/"):
            continue
        disallowed.append(path)
    if disallowed:
        raise RuntimeError(f"npm pack contains unexpected files: {disallowed}")

    return f"0 runtime deps, {len(files)} tarball files verified (dist/esm + dist/cjs + metadata)"


def check_python(tmp: Path, **_kwargs) -> str:
    out_dir = tmp / "python-dist"
    out_dir.mkdir(parents=True, exist_ok=True)

    uv_bin = shutil.which("uv")
    if uv_bin:
        run_cmd(
            [uv_bin, "build", "--directory", str(ROOT / "python"), "--out-dir", str(out_dir)],
            cwd=ROOT,
            label="uv build python",
        )
    else:
        run_cmd(
            [sys.executable, "-m", "build", "--outdir", str(out_dir), str(ROOT / "python")],
            cwd=ROOT,
            label="python -m build",
        )

    wheels = sorted(out_dir.glob("*.whl"))
    sdists = sorted(out_dir.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise RuntimeError(f"Expected 1 wheel and 1 sdist, got wheels={wheels}, sdists={sdists}")

    wheel = wheels[0]
    sdist = sdists[0]
    if not wheel.name.endswith("-py3-none-any.whl"):
        raise RuntimeError(f"Wheel is not py3-none-any: {wheel.name}")

    expected_pkg_files = {
        "is_ai_agent/__init__.py",
        "is_ai_agent/_detector.py",
        "is_ai_agent/_generated.py",
        "is_ai_agent/py.typed",
    }
    metadata_checked = False
    with zipfile.ZipFile(wheel, "r") as zf:
        members = set(zf.namelist())
        non_dist_info = {m for m in members if ".dist-info/" not in m}
        extra = non_dist_info - expected_pkg_files
        missing = expected_pkg_files - non_dist_info
        if extra or missing:
            raise RuntimeError(
                f"Wheel contents mismatch: extra={sorted(extra)}, missing={sorted(missing)}"
            )
        for name in members:
            if name.endswith(".dist-info/METADATA"):
                metadata_checked = True
                meta_text = zf.read(name).decode("utf-8")
                req_lines = [
                    line
                    for line in meta_text.splitlines()
                    if line.lower().startswith("requires-dist:")
                ]
                if req_lines:
                    raise RuntimeError(f"Wheel METADATA must have zero Requires-Dist lines: {req_lines}")
    if not metadata_checked:
        raise RuntimeError(f"Could not find .dist-info/METADATA in {wheel.name}")

    with tarfile.open(sdist, "r:gz") as tf:
        sdist_names = [m.name for m in tf.getmembers()]
        test_entries = [
            name for name in sdist_names if "/tests/" in name or name.endswith("/tests")
        ]
        if test_entries:
            raise RuntimeError(f"Python sdist contains tests/: {test_entries}")

    return f"{wheel.name} (py3-none-any, 0 Requires-Dist, 4 pkg files) + {sdist.name} (no tests/)"


def check_java(tmp: Path, **_kwargs) -> str:
    pom_path = ROOT / "java" / "pom.xml"
    pom_root = ET.parse(pom_path).getroot()
    deps = [el for el in pom_root.iter() if el.tag.rsplit("}", 1)[-1] == "dependency"]
    if deps:
        raise RuntimeError(f"java/pom.xml must have ZERO <dependency> elements, found {len(deps)}")

    classes_dir = tmp / "java-classes"
    classes_dir.mkdir(parents=True, exist_ok=True)
    main_sources = sorted(
        (ROOT / "java" / "src" / "main" / "java" / "io" / "github" / "sdairs" / "isaiagent").glob("*.java")
    )
    if not main_sources:
        raise RuntimeError("No Java main sources found")

    run_cmd(
        [
            "javac",
            "--release",
            "17",
            "-Xlint:all",
            "-Werror",
            "-d",
            str(classes_dir),
            *[str(p) for p in main_sources],
        ],
        cwd=ROOT,
        label="javac main",
    )

    jar_path = tmp / "is-ai-agent.jar"
    run_cmd(
        ["jar", "--create", "--file", str(jar_path), "-C", str(classes_dir), "."],
        cwd=ROOT,
        label="jar create",
    )

    class_count = 0
    with zipfile.ZipFile(jar_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if name.startswith("META-INF/"):
                continue
            if not (name.startswith("io/github/sdairs/isaiagent/") and name.endswith(".class")):
                raise RuntimeError(f"Unexpected entry in Java JAR: {name}")
            base = Path(name).name
            if "Test" in base or "ConformanceDriver" in base:
                raise RuntimeError(f"Test/conformance class leaked into Java JAR: {name}")
            class_count += 1

    if class_count == 0:
        raise RuntimeError("Java JAR contains zero class files")

    return f"0 pom.xml dependencies, JAR verified ({class_count} classes, no test/driver classes)"


def check_csharp(tmp: Path, **_kwargs) -> str:
    csproj = ROOT / "csharp" / "src" / "IsAiAgent" / "IsAiAgent.csproj"
    csproj_root = ET.parse(csproj).getroot()
    pkg_refs = [
        el for el in csproj_root.iter() if el.tag.rsplit("}", 1)[-1] == "PackageReference"
    ]
    if pkg_refs:
        raise RuntimeError(
            f"IsAiAgent.csproj must have ZERO <PackageReference> elements, found {len(pkg_refs)}"
        )

    out_dir = tmp / "nupkg"
    artifacts_dir = tmp / "csharp-artifacts"
    empty_source = tmp / "csharp-empty-nuget"
    out_dir.mkdir(parents=True, exist_ok=True)
    empty_source.mkdir(parents=True, exist_ok=True)

    base_cmd = [
        "dotnet",
        "pack",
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
        run_cmd(base_cmd, cwd=ROOT, env=env, label="dotnet pack")
    except RuntimeError as exc:
        if "Unable to load the service index" not in str(exc):
            raise
        run_cmd(
            [*base_cmd, f"-p:RestoreSources={empty_source}"],
            cwd=ROOT,
            env=env,
            label="dotnet pack (offline)",
        )

    nupkgs = sorted(p for p in out_dir.glob("*.nupkg") if not p.name.endswith(".snupkg"))
    if len(nupkgs) != 1:
        raise RuntimeError(f"Expected 1 .nupkg, found: {nupkgs}")

    nupkg = nupkgs[0]
    required = {
        "lib/netstandard2.1/IsAiAgent.dll",
        "lib/netstandard2.1/IsAiAgent.xml",
        "lib/net8.0/IsAiAgent.dll",
        "lib/net8.0/IsAiAgent.xml",
        "README.md",
    }

    nuspec_checked = False
    with zipfile.ZipFile(nupkg, "r") as zf:
        members = set(zf.namelist())
        missing = required - members
        if missing:
            raise RuntimeError(f"{nupkg.name} missing required files: {sorted(missing)}")

        leaked = [
            m
            for m in sorted(members)
            if "test" in m.lower() or "conformance" in m.lower()
        ]
        if leaked:
            raise RuntimeError(f"{nupkg.name} contains test/conformance artifacts: {leaked}")

        for name in members:
            if name.endswith(".nuspec"):
                nuspec_checked = True
                nuspec_root = ET.fromstring(zf.read(name))
                deps = [
                    el
                    for el in nuspec_root.iter()
                    if el.tag.rsplit("}", 1)[-1] == "dependency"
                ]
                if deps:
                    raise RuntimeError(
                        f"{nupkg.name} .nuspec must have ZERO <dependency> elements, found {len(deps)}"
                    )

    if not nuspec_checked:
        raise RuntimeError(f"Could not find .nuspec inside {nupkg.name}")

    return f"{nupkg.name} (0 deps, netstandard2.1 + net8.0 dll/xml + README.md, no test binaries)"


def check_cpp(tmp: Path, **_kwargs) -> str:
    single_header = ROOT / "cpp" / "single_include" / "is_ai_agent.hpp"
    header_text = single_header.read_text(encoding="utf-8")
    if re.search(r'#\s*include\s*[<"](?:is_ai_agent/)?generated\.hpp[>"]', header_text):
        raise RuntimeError(
            "cpp/single_include/is_ai_agent.hpp must not contain #include \"generated.hpp\""
        )

    build_dir = tmp / "cpp-build"
    install_dir = tmp / "cpp-install"

    run_cmd(
        [
            "cmake",
            "-S",
            str(ROOT),
            "-B",
            str(build_dir),
            "-DIS_AI_AGENT_BUILD_TESTS=OFF",
            "-DIS_AI_AGENT_INSTALL=ON",
            f"-DCMAKE_INSTALL_PREFIX={install_dir}",
        ],
        cwd=ROOT,
        label="cmake configure",
    )
    run_cmd(
        ["cmake", "--install", str(build_dir)],
        cwd=ROOT,
        label="cmake install",
    )

    required_headers = [
        install_dir / "include" / "is_ai_agent" / "is_ai_agent.hpp",
        install_dir / "include" / "is_ai_agent" / "generated.hpp",
    ]
    for hdr in required_headers:
        if not hdr.is_file():
            raise RuntimeError(f"Missing installed C++ header: {hdr.relative_to(install_dir)}")

    required_cmake = {
        "is_ai_agentConfig.cmake",
        "is_ai_agentConfigVersion.cmake",
        "is_ai_agentTargets.cmake",
    }
    found_cmake = {p.name for p in install_dir.rglob("*.cmake")}
    missing_cmake = required_cmake - found_cmake
    if missing_cmake:
        raise RuntimeError(f"Missing installed CMake config files: {sorted(missing_cmake)}")

    return "single-header standalone, CMake install verified (headers + Config/ConfigVersion/Targets)"


CHECKS = {
    "rust": check_rust,
    "go": check_go,
    "js": check_js,
    "python": check_python,
    "java": check_java,
    "csharp": check_csharp,
    "cpp": check_cpp,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lang",
        action="append",
        choices=ALL_LANGS,
        dest="langs",
        help="Language(s) to check (repeatable; defaults to all 7).",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Passed through to .github/scripts/check-package.py for Rust.",
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=0,
        help="Max concurrent language package checks (default: 0 = all selected in parallel).",
    )
    args = parser.parse_args(argv)

    if args.jobs < 0:
        parser.error("--jobs must be >= 0")

    selected = list(dict.fromkeys(args.langs)) if args.langs else list(ALL_LANGS)
    failures: list[tuple[str, str]] = []

    def run_check(lang: str, tmp: Path) -> tuple[bool, str]:
        try:
            return True, CHECKS[lang](tmp, allow_dirty=args.allow_dirty)
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)

    max_workers = len(selected) if args.jobs == 0 else min(args.jobs, len(selected))
    with tempfile.TemporaryDirectory(prefix="is-ai-agent-pkgcheck-") as tmp_str:
        tmp = Path(tmp_str)
        if max_workers <= 1:
            results = {lang: run_check(lang, tmp) for lang in selected}
        else:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {lang: executor.submit(run_check, lang, tmp) for lang in selected}
                results = {lang: futures[lang].result() for lang in selected}

        for lang in selected:
            ok, message = results[lang]
            if ok:
                print(f"[PASS] {lang:<8} {message}")
            else:
                print(f"[FAIL] {lang:<8} {message}", file=sys.stderr)
                failures.append((lang, message))

    if failures:
        print(f"\nPackage checks FAILED for: {', '.join(lang for lang, _ in failures)}", file=sys.stderr)
        return 1

    print(f"\nAll {len(selected)} language package checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
