#!/usr/bin/env python3
"""Generate language bindings and documentation from spec/rules.json."""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from codegen.spec import load_spec  # noqa: E402

TARGET_MODULES: dict[str, str] = {
    "rust": "codegen.rust_gen",
    "docs": "codegen.docs_gen",
    "go": "codegen.go_gen",
    "js": "codegen.js_gen",
    "python": "codegen.python_gen",
    "java": "codegen.java_gen",
    "csharp": "codegen.csharp_gen",
    "cpp": "codegen.cpp_gen",
}


def discover_targets() -> dict[str, Callable[[dict[str, Any]], dict[Path, str]]]:
    """Return available codegen target generators present in scripts/codegen/."""
    available: dict[str, Callable[[dict[str, Any]], dict[Path, str]]] = {}
    for target, module_name in TARGET_MODULES.items():
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as err:
            if err.name == module_name:
                continue
            raise
        gen_fn = getattr(module, "generate", None)
        if callable(gen_fn):
            available[target] = gen_fn
    return available


def parse_args(argv: list[str], available_targets: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if any generated file is missing or differs from spec/rules.json.",
    )
    parser.add_argument(
        "--target",
        action="append",
        choices=available_targets,
        help="Target to generate (repeatable; defaults to all registered targets).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    targets = discover_targets()
    if not targets:
        print("error: no codegen targets found in scripts/codegen/", file=sys.stderr)
        return 1

    args = parse_args(sys.argv[1:] if argv is None else argv, list(targets))
    selected = args.target if args.target else list(targets)
    spec = load_spec(ROOT)

    outputs: dict[Path, str] = {}
    for name in selected:
        generated = targets[name](spec)
        for rel_path, content in generated.items():
            if rel_path in outputs:
                raise ValueError(f"Duplicate generated file target: {rel_path}")
            outputs[rel_path] = content

    if args.check:
        stale: list[Path] = []
        for rel_path, expected in sorted(outputs.items()):
            abs_path = ROOT / rel_path
            if not abs_path.exists():
                print(f"error: missing generated file {rel_path}", file=sys.stderr)
                stale.append(rel_path)
            else:
                current = abs_path.read_text(encoding="utf-8")
                if current != expected:
                    print(f"error: out-of-date generated file {rel_path}", file=sys.stderr)
                    stale.append(rel_path)
        if stale:
            print(
                "Run `python3 scripts/generate.py` to regenerate stale files.",
                file=sys.stderr,
            )
            return 1
        print(
            f"All {len(outputs)} generated file(s) across {len(selected)} target(s) are up to date."
        )
        return 0

    for rel_path, content in sorted(outputs.items()):
        abs_path = ROOT / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_text(content, encoding="utf-8")
        print(f"Wrote {rel_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
