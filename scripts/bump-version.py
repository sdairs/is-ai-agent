#!/usr/bin/env python3
"""Bump the monorepo version across VERSION, every language manifest, and versioned README snippets."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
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
        raise ValueError(
            f"Invalid semver version {version!r}; expected X.Y.Z or X.Y.Z-prerelease"
        )
    return version


def cmake_numeric_version(version: str) -> str:
    return version.split("-", 1)[0]


def cargo_readme_version(version: str) -> str:
    if "-" in version:
        return version
    major, minor, _patch = version.split(".", 2)
    if major == "0" and minor == "0":
        return version
    return f"{major}.{minor}"


def replace_toml_section_version(text: str, section: str, new_version: str) -> tuple[str, str]:
    lines = text.splitlines(keepends=True)
    in_section = False
    old_version: str | None = None
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_section = stripped == f"[{section}]"
            out.append(line)
            continue
        if in_section and old_version is None:
            m = re.match(r'^(\s*version\s*=\s*")([^"]+)(".*)$', line.rstrip("\r\n"))
            if m:
                old_version = m.group(2)
                newline = line[len(line.rstrip("\r\n")) :]
                out.append(f"{m.group(1)}{new_version}{m.group(3)}{newline}")
                continue
        out.append(line)
    if old_version is None:
        raise ValueError(f"Could not find [{section}] version")
    return "".join(out), old_version


def replace_cargo_lock(text: str, new_version: str) -> tuple[str, str]:
    pattern = re.compile(
        r'(\[\[package\]\]\s*\nname\s*=\s*"is-ai-agent"\s*\nversion\s*=\s*")([^"]+)(")'
    )
    m = pattern.search(text)
    if not m:
        raise ValueError("Could not find is-ai-agent package entry in Cargo.lock")
    old_version = m.group(2)
    updated = pattern.sub(rf"\g<1>{new_version}\g<3>", text, count=1)
    return updated, old_version


def replace_json_top_version(text: str, new_version: str) -> tuple[str, str]:
    data = json.loads(text)
    old_version = data["version"]
    pattern = re.compile(r'^(\s*"version"\s*:\s*")([^"]+)(")', re.MULTILINE)
    m = pattern.search(text)
    if not m:
        raise ValueError('Could not locate "version" field')
    updated = pattern.sub(rf"\g<1>{new_version}\g<3>", text, count=1)
    return updated, old_version


def replace_package_lock(text: str, new_version: str) -> tuple[str, str]:
    data = json.loads(text)
    old_version = data["version"]
    data["version"] = new_version
    if isinstance(data.get("packages"), dict) and isinstance(data["packages"].get(""), dict):
        data["packages"][""]["version"] = new_version
    updated = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    return updated, old_version


def replace_python_init(text: str, new_version: str) -> tuple[str, str]:
    pattern = re.compile(r'^(__version__\s*=\s*")([^"]+)(")', re.MULTILINE)
    m = pattern.search(text)
    if not m:
        raise ValueError("Could not locate __version__ in python/src/is_ai_agent/__init__.py")
    old_version = m.group(2)
    updated = pattern.sub(rf"\g<1>{new_version}\g<3>", text, count=1)
    return updated, old_version


def replace_maven_pom(text: str, new_version: str) -> tuple[str, str]:
    pattern = re.compile(
        r"(<artifactId>is-ai-agent</artifactId>\s*<version>)([^<]+)(</version>)"
    )
    m = pattern.search(text)
    if not m:
        raise ValueError("Could not locate <artifactId>is-ai-agent</artifactId><version> in java/pom.xml")
    old_version = m.group(2).strip()
    updated = pattern.sub(rf"\g<1>{new_version}\g<3>", text, count=1)
    return updated, old_version


def replace_csproj(text: str, new_version: str) -> tuple[str, str]:
    pattern = re.compile(r"(<Version>)([^<]+)(</Version>)")
    m = pattern.search(text)
    if not m:
        raise ValueError("Could not locate <Version> in IsAiAgent.csproj")
    old_version = m.group(2).strip()
    updated = pattern.sub(rf"\g<1>{new_version}\g<3>", text, count=1)
    return updated, old_version


def replace_cmake(text: str, new_cmake_version: str) -> tuple[str, str]:
    pattern = re.compile(
        r"(project\(\s*is_ai_agent\s+VERSION\s+)([0-9]+\.[0-9]+\.[0-9]+)(\b)"
    )
    m = pattern.search(text)
    if not m:
        raise ValueError("Could not locate project(is_ai_agent VERSION ...)")
    old_version = m.group(2)
    updated = pattern.sub(rf"\g<1>{new_cmake_version}\g<3>", text, count=1)
    return updated, old_version


def replace_all_regex(
    text: str,
    pattern: re.Pattern[str],
    new_version: str,
    description: str,
    *,
    has_trailing_group: bool = True,
) -> tuple[str, list[str]]:
    matches = [m.group(2).strip() for m in pattern.finditer(text)]
    if not matches:
        raise ValueError(f"Could not locate {description}")
    if has_trailing_group:
        updated = pattern.sub(lambda m: f"{m.group(1)}{new_version}{m.group(3)}", text)
    else:
        updated = pattern.sub(lambda m: f"{m.group(1)}{new_version}", text)
    return updated, matches


def replace_root_readme(text: str, new_version: str, new_cargo_version: str) -> tuple[str, str]:
    updated, old_cargo = replace_all_regex(
        text, CARGO_README_RE, new_cargo_version, "Cargo.toml snippet in README.md"
    )
    updated, old_java_table = replace_all_regex(
        updated,
        MAVEN_COORD_RE,
        new_version,
        "Java Maven coordinate in README.md",
        has_trailing_group=False,
    )
    updated, old_java_xml = replace_all_regex(
        updated, MAVEN_XML_RE, new_version, "Java Maven XML snippet in README.md"
    )
    updated, old_cpp = replace_all_regex(
        updated,
        CMAKE_FETCHCONTENT_RE,
        new_version,
        "C++ FetchContent GIT_TAG in README.md",
        has_trailing_group=False,
    )
    old_full = ", ".join(dict.fromkeys([*old_java_table, *old_java_xml, *old_cpp]))
    old_cargo_str = ", ".join(dict.fromkeys(old_cargo))
    return updated, f"{old_full} (cargo {old_cargo_str})"


def replace_java_readme(text: str, new_version: str) -> tuple[str, str]:
    updated, old_xml = replace_all_regex(
        text, MAVEN_XML_RE, new_version, "Maven XML snippet in java/README.md"
    )
    updated, old_gradle = replace_all_regex(
        updated,
        MAVEN_COORD_RE,
        new_version,
        "Gradle snippet in java/README.md",
        has_trailing_group=False,
    )
    return updated, ", ".join(dict.fromkeys([*old_xml, *old_gradle]))


def replace_cpp_readme(text: str, new_version: str) -> tuple[str, str]:
    updated, old_cpp = replace_all_regex(
        text,
        CMAKE_FETCHCONTENT_RE,
        new_version,
        "CMake FetchContent GIT_TAG in cpp/README.md",
        has_trailing_group=False,
    )
    return updated, ", ".join(dict.fromkeys(old_cpp))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_version", help="New semver version (e.g. 0.9.0 or 0.9.0-rc.1)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned updates without modifying any files.",
    )
    args = parser.parse_args(argv)

    try:
        new_version = validate_semver(args.new_version)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    new_cmake = cmake_numeric_version(new_version)
    new_cargo = cargo_readme_version(new_version)

    targets: list[tuple[Path, str, str, str]] = []

    def plan(rel_path: str, updater, target_ver: str) -> None:
        path = ROOT / rel_path
        original = path.read_text(encoding="utf-8")
        updated, old_ver = updater(original, target_ver)
        targets.append((path, old_ver, target_ver, updated))

    plan("VERSION", lambda text, v: (f"{v}\n", text.strip()), new_version)
    plan("Cargo.toml", lambda text, v: replace_toml_section_version(text, "package", v), new_version)
    plan("Cargo.lock", replace_cargo_lock, new_version)
    plan("js/package.json", replace_json_top_version, new_version)
    if (ROOT / "js" / "package-lock.json").is_file():
        plan("js/package-lock.json", replace_package_lock, new_version)
    plan("python/pyproject.toml", lambda text, v: replace_toml_section_version(text, "project", v), new_version)
    plan("python/src/is_ai_agent/__init__.py", replace_python_init, new_version)
    plan("java/pom.xml", replace_maven_pom, new_version)
    plan("csharp/src/IsAiAgent/IsAiAgent.csproj", replace_csproj, new_version)
    plan("CMakeLists.txt", replace_cmake, new_cmake)
    plan("cpp/CMakeLists.txt", replace_cmake, new_cmake)
    plan(
        "README.md",
        lambda text, _: replace_root_readme(text, new_version, new_cargo),
        f"{new_version} (cargo {new_cargo})",
    )
    plan("java/README.md", replace_java_readme, new_version)
    plan("cpp/README.md", replace_cpp_readme, new_version)

    action = "Would update" if args.dry_run else "Updated"
    for path, old_ver, target_ver, updated in targets:
        rel = path.relative_to(ROOT)
        if not args.dry_run:
            path.write_text(updated, encoding="utf-8")
        print(f"{action:<13} {str(rel):<38} {old_ver} -> {target_ver}")

    if args.dry_run:
        print("\nDry run complete; no files were modified.")
        return 0

    print("\nRunning scripts/check-versions.py to verify consistency...")
    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check-versions.py")],
        cwd=ROOT,
    )
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
