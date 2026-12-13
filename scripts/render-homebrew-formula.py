#!/usr/bin/env python3
"""Render the Homebrew formula (Formula/is-ai-agent.rb) for a release."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_REPO = "sdairs/is-ai-agent"
BINARY_NAME = "is-ai-agent"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

TARGETS = {
    "darwin_arm64": "aarch64-apple-darwin",
    "darwin_x86_64": "x86_64-apple-darwin",
    "linux_arm64": "aarch64-unknown-linux-musl",
    "linux_x86_64": "x86_64-unknown-linux-musl",
}


def normalize_version(raw: str) -> str:
    version = raw.strip().removeprefix("v")
    if not version or any(ch.isspace() or ch in '/"' for ch in version):
        raise ValueError(f"invalid version string: {raw!r}")
    return version


def validate_sha256(digest: str, label: str) -> str:
    normalized = digest.strip().lower()
    if not SHA256_RE.match(normalized):
        raise ValueError(f"invalid SHA-256 digest for {label}: {digest!r}")
    return normalized


def parse_checksum_file(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            token = stripped.split()[0]
            return validate_sha256(token, str(path))
    raise ValueError(f"checksum file is empty: {path}")


def read_checksums_from_dir(checksum_dir: Path, version: str) -> dict[str, str]:
    if not checksum_dir.is_dir():
        raise FileNotFoundError(f"checksum directory does not exist: {checksum_dir}")

    tag = f"v{version}"
    checksums: dict[str, str] = {}
    for key, target in TARGETS.items():
        candidates = [
            checksum_dir / f"{BINARY_NAME}-{tag}-{target}.sha256",
            checksum_dir / f"{BINARY_NAME}-{tag}-{target}.tar.gz.sha256",
        ]
        found = next((path for path in candidates if path.is_file()), None)
        if found is None:
            expected = " or ".join(p.name for p in candidates)
            raise FileNotFoundError(
                f"missing checksum file for {target} in {checksum_dir} (expected {expected})"
            )
        checksums[key] = parse_checksum_file(found)
    return checksums


def render_formula(version: str, checksums: dict[str, str], repo: str = DEFAULT_REPO) -> str:
    tag = f"v{version}"
    base = f"https://github.com/{repo}/releases/download/{tag}"

    return f"""\
class IsAiAgent < Formula
  desc "Detect whether a CLI is being run by an AI coding agent and identify which one"
  homepage "https://github.com/{repo}"
  version "{version}"
  license "MIT OR Apache-2.0"

  on_macos do
    on_arm do
      url "{base}/{BINARY_NAME}-{tag}-{TARGETS['darwin_arm64']}.tar.gz"
      sha256 "{checksums['darwin_arm64']}"
    end

    on_intel do
      url "{base}/{BINARY_NAME}-{tag}-{TARGETS['darwin_x86_64']}.tar.gz"
      sha256 "{checksums['darwin_x86_64']}"
    end
  end

  on_linux do
    on_arm do
      url "{base}/{BINARY_NAME}-{tag}-{TARGETS['linux_arm64']}.tar.gz"
      sha256 "{checksums['linux_arm64']}"
    end

    on_intel do
      url "{base}/{BINARY_NAME}-{tag}-{TARGETS['linux_x86_64']}.tar.gz"
      sha256 "{checksums['linux_x86_64']}"
    end
  end

  def install
    bin.install "{BINARY_NAME}"
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/{BINARY_NAME} --version")
    assert_match "claude-code", shell_output("#{{bin}}/{BINARY_NAME} --list")
  end
end
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Provide either --checksum-dir (containing the four release .sha256 files) "
            "or all four --sha256-* arguments."
        ),
    )
    parser.add_argument(
        "--version",
        required=True,
        help="Release version, with or without leading 'v' (e.g. 0.8.0 or v0.8.0)",
    )
    parser.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help=f"GitHub repository in owner/name form (default: {DEFAULT_REPO})",
    )
    parser.add_argument(
        "--checksum-dir",
        type=Path,
        help="Directory containing release .sha256 files for all 4 macOS/Linux targets",
    )
    parser.add_argument(
        "--sha256-darwin-arm64",
        "--sha256-aarch64-apple-darwin",
        dest="darwin_arm64",
        help="SHA-256 for aarch64-apple-darwin.tar.gz",
    )
    parser.add_argument(
        "--sha256-darwin-x86_64",
        "--sha256-x86_64-apple-darwin",
        dest="darwin_x86_64",
        help="SHA-256 for x86_64-apple-darwin.tar.gz",
    )
    parser.add_argument(
        "--sha256-linux-arm64",
        "--sha256-aarch64-unknown-linux-musl",
        dest="linux_arm64",
        help="SHA-256 for aarch64-unknown-linux-musl.tar.gz",
    )
    parser.add_argument(
        "--sha256-linux-x86_64",
        "--sha256-x86_64-unknown-linux-musl",
        dest="linux_x86_64",
        help="SHA-256 for x86_64-unknown-linux-musl.tar.gz",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write rendered formula to this file path instead of stdout",
    )
    return parser


def resolve_checksums(args: argparse.Namespace, version: str) -> dict[str, str]:
    explicit = {
        key: getattr(args, key)
        for key in TARGETS
        if getattr(args, key) is not None
    }

    if args.checksum_dir is not None and explicit:
        raise ValueError("cannot combine --checksum-dir with explicit --sha256-* arguments")

    if args.checksum_dir is not None:
        return read_checksums_from_dir(args.checksum_dir, version)

    missing = [key for key in TARGETS if key not in explicit]
    if missing:
        flags = ", ".join(f"--sha256-{key.replace('_', '-')}" for key in missing)
        raise ValueError(
            f"provide --checksum-dir or all four --sha256-* flags (missing: {flags})"
        )

    return {key: validate_sha256(explicit[key], TARGETS[key]) for key in TARGETS}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        version = normalize_version(args.version)
        checksums = resolve_checksums(args, version)
    except (ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    formula = render_formula(version=version, checksums=checksums, repo=args.repo)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(formula, encoding="utf-8")
    else:
        sys.stdout.write(formula)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
