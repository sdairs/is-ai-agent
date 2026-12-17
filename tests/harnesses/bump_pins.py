#!/usr/bin/env python3
"""Check or update pinned harness versions in tests/harnesses/harnesses.json."""
import argparse
import json
import sys
from pathlib import Path

import releases

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "harnesses.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness", action="append", help="Limit to specific harness ID(s)")
    parser.add_argument("--check", action="store_true",
                        help="Exit non-zero if any selected harness pin is behind latest")
    args = parser.parse_args(argv)

    harnesses = json.loads(MANIFEST.read_text(encoding="utf-8"))
    selected = args.harness or list(harnesses)
    unknown = [h for h in selected if h not in harnesses]
    if unknown:
        print(f"error: unknown harness(es): {', '.join(unknown)}", file=sys.stderr)
        return 2

    updates = []
    failures = []
    for name in selected:
        pinned = harnesses[name]
        try:
            resolved = releases.resolve(name, pinned, "latest")
            candidate = releases.manifest_entry(resolved, base=pinned)
        except Exception as exc:  # noqa: BLE001
            failures.append((name, f"{type(exc).__name__}: {exc}"))
            print(f"[ERR     ] {name:18s} {pinned['version']} -> {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        if candidate != pinned:
            updates.append((name, pinned["version"], candidate["version"]))
            print(f"[UPDATE  ] {name:18s} {pinned['version']} -> {candidate['version']}")
            if not args.check:
                harnesses[name] = candidate
        else:
            print(f"[CURRENT ] {name:18s} {pinned['version']}")

    if not args.check and updates:
        MANIFEST.write_text(json.dumps(harnesses, indent=2) + "\n", encoding="utf-8")
        print(f"\nUpdated {len(updates)} harness pin(s) in {MANIFEST.relative_to(HERE.parents[1])}.")

    if failures:
        print(f"\n{len(failures)} harness(es) failed resolution.", file=sys.stderr)
        return 1
    if args.check and updates:
        print(f"\n{len(updates)} harness pin(s) are behind latest.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
