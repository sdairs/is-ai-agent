#!/usr/bin/env python3
"""Verify that VERSION matches every language manifest in the monorepo."""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)


def validate_semver(version: str) -> str:
    version = version.strip()
    if not SEMVER_RE.match(version):
        raise ValueError(f"Invalid semver version: {version!r}")
    return version


def cmake_numeric_version(version: str) -> str:
    """CMake project(... VERSION ...) only supports numeric MAJOR.MINOR.PATCH."""
    return version.split("-", 1)[0]


def read_toml_section_version(path: Path, section: str) -> str:
    in_section = False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_section = stripped == f"[{section}]"
            continue
        if in_section:
            m = re.match(r'^version\s*=\s*"([^"]+)"', stripped)
            if m:
                return m.group(1)
    raise ValueError(f"Could not find [{section}] version in {path.relative_to(ROOT)}")


def read_cargo_lock_version(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    m = re.search(
        r'\[\[package\]\]\s*\nname\s*=\s*"is-ai-agent"\s*\nversion\s*=\s*"([^"]+)"',
        text,
    )
    if not m:
        raise ValueError(f"Could not find is-ai-agent package version in {path.relative_to(ROOT)}")
    return m.group(1)


def read_json_version(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    version = data.get("version")
    if not isinstance(version, str):
        raise ValueError(f"Could not find string 'version' in {path.relative_to(ROOT)}")
    return version


def read_package_lock_versions(path: Path) -> list[tuple[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    results: list[tuple[str, str]] = []
    top = data.get("version")
    if not isinstance(top, str):
        raise ValueError(f"Missing top-level 'version' in {path.relative_to(ROOT)}")
    results.append((f"{path.relative_to(ROOT)} (top-level)", top))
    packages = data.get("packages")
    if isinstance(packages, dict) and isinstance(packages.get(""), dict):
        root_pkg = packages[""].get("version")
        if isinstance(root_pkg, str):
            results.append((f'{path.relative_to(ROOT)} (packages[""])', root_pkg))
    return results


def read_python_init_version(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not m:
        raise ValueError(f"Could not find __version__ in {path.relative_to(ROOT)}")
    return m.group(1)


def read_maven_version(path: Path) -> str:
    root = ET.parse(path).getroot()
    for child in root:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "version" and child.text:
            return child.text.strip()
    raise ValueError(f"Could not find project <version> in {path.relative_to(ROOT)}")


def read_csproj_version(path: Path) -> str:
    root = ET.parse(path).getroot()
    for pg in root.findall("PropertyGroup"):
        ver = pg.find("Version")
        if ver is not None and ver.text:
            return ver.text.strip()
    raise ValueError(f"Could not find <Version> in {path.relative_to(ROOT)}")


def read_cmake_version(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"project\(\s*is_ai_agent\s+VERSION\s+([0-9]+\.[0-9]+\.[0-9]+)\b", text)
    if not m:
        raise ValueError(f"Could not find project(is_ai_agent VERSION ...) in {path.relative_to(ROOT)}")
    return m.group(1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tag",
        default=None,
        help="Optional git tag (e.g. v0.8.1 or 0.8.1) to verify against VERSION.",
    )
    args = parser.parse_args(argv)

    version_file = ROOT / "VERSION"
    expected = validate_semver(version_file.read_text(encoding="utf-8"))
    expected_cmake = cmake_numeric_version(expected)

    checks: list[tuple[str, str, str]] = []
    checks.append(("VERSION", expected, expected))

    if args.tag is not None:
        normalized_tag = args.tag.removeprefix("v")
        checks.append((f"--tag ({args.tag})", normalized_tag, expected))

    checks.append(("Cargo.toml", read_toml_section_version(ROOT / "Cargo.toml", "package"), expected))
    checks.append(("Cargo.lock", read_cargo_lock_version(ROOT / "Cargo.lock"), expected))
    checks.append(("js/package.json", read_json_version(ROOT / "js" / "package.json"), expected))

    pkg_lock = ROOT / "js" / "package-lock.json"
    if pkg_lock.is_file():
        for label, found in read_package_lock_versions(pkg_lock):
            checks.append((label, found, expected))

    checks.append(
        ("python/pyproject.toml", read_toml_section_version(ROOT / "python" / "pyproject.toml", "project"), expected)
    )
    checks.append(
        ("python/src/is_ai_agent/__init__.py", read_python_init_version(ROOT / "python" / "src" / "is_ai_agent" / "__init__.py"), expected)
    )
    checks.append(("java/pom.xml", read_maven_version(ROOT / "java" / "pom.xml"), expected))
    checks.append(
        ("csharp/src/IsAiAgent/IsAiAgent.csproj", read_csproj_version(ROOT / "csharp" / "src" / "IsAiAgent" / "IsAiAgent.csproj"), expected)
    )
    checks.append(("CMakeLists.txt", read_cmake_version(ROOT / "CMakeLists.txt"), expected_cmake))
    checks.append(("cpp/CMakeLists.txt", read_cmake_version(ROOT / "cpp" / "CMakeLists.txt"), expected_cmake))

    mismatches = 0
    for label, actual, target in checks:
        ok = actual == target
        status = "OK" if ok else "MISMATCH"
        extra = "" if ok else f" (expected {target})"
        print(f"[{status:<8}] {label:<42} {actual}{extra}")
        if not ok:
            mismatches += 1

    if mismatches:
        print(f"\nVersion check FAILED: {mismatches} mismatch(es).", file=sys.stderr)
        return 1

    print(f"\nAll {len(checks)} version checks passed (VERSION = {expected}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
