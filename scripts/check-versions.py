#!/usr/bin/env python3
"""Verify that VERSION matches every language manifest and versioned README snippet."""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEMVER_PART = (
    r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
CARGO_VER_PART = (
    r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?)?"
)
SEMVER_RE = re.compile(rf"^{SEMVER_PART}$")
CARGO_README_RE = re.compile(
    rf'^((?:#\s*)?is-ai-agent\s*=\s*(?:\{{\s*version\s*=\s*)?")({CARGO_VER_PART})(")',
    re.MULTILINE,
)
MAVEN_COORD_RE = re.compile(rf"(io\.github\.sdairs:is-ai-agent:)({SEMVER_PART})")
MAVEN_XML_RE = re.compile(
    r"(<artifactId>is-ai-agent</artifactId>\s*<version>)([^<]+)(</version>)"
)
CMAKE_FETCHCONTENT_RE = re.compile(
    rf"(GIT_REPOSITORY\s+https://github\.com/sdairs/is-ai-agent\.git\s*\n\s*GIT_TAG\s+v)({SEMVER_PART})"
)


def validate_semver(version: str) -> str:
    version = version.strip()
    if not SEMVER_RE.match(version):
        raise ValueError(f"Invalid semver version: {version!r}")
    return version


def cmake_numeric_version(version: str) -> str:
    """CMake project(... VERSION ...) only supports numeric MAJOR.MINOR.PATCH."""
    return version.split("-", 1)[0]


def cargo_readme_version(version: str) -> str:
    """Cargo README dependency requirement (MAJOR.MINOR for stable releases, full version for prereleases)."""
    if "-" in version:
        return version
    major, minor, _patch = version.split(".", 2)
    if major == "0" and minor == "0":
        return version
    return f"{major}.{minor}"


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


def read_regex_versions(
    path: Path,
    pattern: re.Pattern[str],
    group: int,
    label_prefix: str,
) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    matches = [m.group(group).strip() for m in pattern.finditer(text)]
    if not matches:
        raise ValueError(f"Could not find {label_prefix} version in {path.relative_to(ROOT)}")
    if len(matches) == 1:
        return [(f"{path.relative_to(ROOT)} ({label_prefix})", matches[0])]
    return [
        (f"{path.relative_to(ROOT)} ({label_prefix} #{idx})", value)
        for idx, value in enumerate(matches, start=1)
    ]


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
    expected_cargo = cargo_readme_version(expected)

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

    for label, found in read_regex_versions(ROOT / "README.md", CARGO_README_RE, 2, "Cargo.toml"):
        checks.append((label, found, expected_cargo))
    for label, found in read_regex_versions(ROOT / "README.md", MAVEN_COORD_RE, 2, "Java table"):
        checks.append((label, found, expected))
    for label, found in read_regex_versions(ROOT / "README.md", MAVEN_XML_RE, 2, "Java Maven"):
        checks.append((label, found, expected))
    for label, found in read_regex_versions(
        ROOT / "README.md", CMAKE_FETCHCONTENT_RE, 2, "C++ FetchContent"
    ):
        checks.append((label, found, expected))
    for label, found in read_regex_versions(ROOT / "java" / "README.md", MAVEN_XML_RE, 2, "Maven"):
        checks.append((label, found, expected))
    for label, found in read_regex_versions(ROOT / "java" / "README.md", MAVEN_COORD_RE, 2, "Gradle"):
        checks.append((label, found, expected))
    for label, found in read_regex_versions(
        ROOT / "cpp" / "README.md", CMAKE_FETCHCONTENT_RE, 2, "CMake FetchContent"
    ):
        checks.append((label, found, expected))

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
