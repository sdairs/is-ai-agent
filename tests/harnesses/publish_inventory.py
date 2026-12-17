#!/usr/bin/env python3
"""Publish generated inventory and verified harness pin proposals from trusted default-branch runs only."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

import inventory
import releases
import run

BRANCH = "codex/harness-inventory"
MARKER = "<!-- is-ai-agent:harness-inventory -->"
PATHS = {str(inventory.DATA), str(inventory.MANIFEST)}


class GitHub:
    def __init__(self, repository):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("Invalid repository")
        self.prefix = "repos/" + repository

    def call(self, path, method="GET", payload=None):
        # The API rejects a trailing slash, so the repository itself is "".
        endpoint = self.prefix + ("/" + path if path else "")
        command = ["gh", "api", endpoint, "--method", method]
        if payload is not None:
            command += ["--input", "-"]
        response = subprocess.run(command, input=json.dumps(payload) if payload is not None else None,
                                  capture_output=True, text=True, timeout=60)
        if response.returncode:
            raise RuntimeError("GitHub inventory publication request failed; no response body retained")
        return json.loads(response.stdout)


def validate_errors(errors):
    if not isinstance(errors, dict):
        raise ValueError("Invalid errors")
    for name, error in errors.items():
        if (name not in run.HARNESS or set(error) not in ({"stage", "reason"}, {"stage", "reason", "version"}) or error["stage"] not in inventory.STAGES
                or error["reason"] not in {"missing_or_duplicate_artifact", "unverified_execution", "invalid_or_incomplete_evidence"}):
            raise ValueError("Invalid error fields")
        if error.get("version") is not None:
            releases.exact_version(error["version"])


def publish(api, old, new, errors, runs, *, default_branch, tested_sha, run_url,
            old_manifest=None, new_manifest=None):
    inventory.validate_document(old)
    inventory.validate_document(new)
    validate_errors(errors)
    inventory.validate_runs(runs)
    if (old_manifest is None) != (new_manifest is None):
        raise ValueError("Both old_manifest and new_manifest must be provided together")
    pin_changes = {}
    if old_manifest is not None:
        inventory.validate_manifest(new_manifest, old_manifest)
        pin_changes = inventory.manifest_difference(old_manifest, new_manifest)
        for name in pin_changes:
            if name in errors or name not in runs or runs[name]["outcome"] == "detection_regression":
                raise ValueError("Failed or regressing probes must retain previous harness pin")
    if not re.fullmatch(inventory.URL, run_url) or not re.fullmatch(r"[0-9a-f]{40}", tested_sha):
        raise ValueError("Invalid publication provenance")
    for name in run.HARNESS:
        if name in errors:
            if new.get(name) != old.get(name):
                raise ValueError("Failed probes must retain previous inventory")
        elif name not in new or name not in runs:
            raise ValueError("Missing harness or run without a reported failure")
    changes = inventory.difference(old, new)
    # Prevent a stale weekly result from proposing updates against newer code.
    base = api.call("git/ref/heads/" + quote(default_branch, safe=""))["object"]["sha"]
    if base != tested_sha:
        raise ValueError("Default branch advanced; rerun the inventory workflow")
    owner = api.prefix.split("/")[1]
    prs = api.call("pulls?state=open&head=" + quote(owner + ":" + BRANCH, safe="") + "&per_page=100")
    if len(prs) > 1 or any(MARKER not in (p.get("body") or "") or p["user"]["login"] != "github-actions[bot]" for p in prs):
        raise ValueError("Inventory branch has an unrelated pull request")
    pr_url = None
    if changes or pin_changes:
        refs = api.call("git/matching-refs/heads/" + quote(BRANCH, safe=""))
        exact = [r for r in refs if r["ref"] == "refs/heads/" + BRANCH]
        branch_sha = exact[0]["object"]["sha"] if exact else None
        if branch_sha:
            comparison = api.call("compare/" + base + "..." + branch_sha)
            if any(f["filename"] not in PATHS for f in comparison.get("files", [])):
                raise ValueError("Inventory branch contains changes outside generated files")
        tree = api.call("git/commits/" + base)["tree"]["sha"]
        content = {}
        if changes:
            content[str(inventory.DATA)] = json.dumps(new, indent=2, sort_keys=True) + "\n"
        if pin_changes:
            content[str(inventory.MANIFEST)] = json.dumps(new_manifest, indent=2) + "\n"
        tree = api.call("git/trees", "POST", {"base_tree": tree, "tree": [
            {"path": path, "mode": "100644", "type": "blob", "content": value} for path, value in content.items()]})["sha"]
        # Existing proposals are updated by a fast-forward merge commit. No
        # force push, and no checkout or execution of downloaded artifact code.
        parents = list(dict.fromkeys([branch_sha, base])) if branch_sha else [base]
        message = ("Refresh observed harness environment inventory and verified pins"
                   if pin_changes else "Refresh observed harness environment inventory")
        commit = api.call("git/commits", "POST", {"message": message,
                                                   "tree": tree, "parents": parents})["sha"]
        if branch_sha:
            api.call("git/refs/heads/" + quote(BRANCH, safe=""), "PATCH", {"sha": commit, "force": False})
        else:
            api.call("git/refs", "POST", {"ref": "refs/heads/" + BRANCH, "sha": commit})
        body = MARKER + "\n\n" + inventory.report_markdown(changes, errors, run_url, runs, pin_changes=pin_changes)
        body += "\nThis proposal updates only the generated inventory and verified harness pins. Merging it records observations and advances verified CI pins; it does not approve any detector rule.\n"
        title = ("Refresh harness environment inventory and pins"
                 if pin_changes else "Refresh harness environment inventory")
        if prs:
            pr = api.call("pulls/" + str(prs[0]["number"]), "PATCH", {"title": title, "body": body})
        else:
            pr = api.call("pulls", "POST", {"title": title, "head": BRANCH,
                                            "base": default_branch, "body": body})
        pr_url = pr["html_url"]
    elif prs and not errors:
        # Latest observations and pins match main while a proposal was pending.
        # Do not leave an obsolete inventory proposal open.
        api.call("pulls/" + str(prs[0]["number"]), "PATCH", {"state": "closed"})
    return {"changes": len(changes), "pin_changes": len(pin_changes), "unavailable": len(errors), "pull_request": pr_url}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("GITHUB_EVENT_NAME") not in {"schedule", "workflow_dispatch"}:
        raise ValueError("Publishing is restricted to trusted scheduled/manual runs")
    api = GitHub(os.environ["GITHUB_REPOSITORY"])
    default = api.call("")["default_branch"]
    if os.environ.get("GITHUB_REF") != "refs/heads/" + default:
        raise ValueError("Publishing is restricted to the default branch")
    old = json.loads((run.ROOT / inventory.DATA).read_text()) if (run.ROOT / inventory.DATA).exists() else inventory.empty()
    new = json.loads((args.artifacts / "observed.json").read_text())
    old_manifest = json.loads((run.ROOT / inventory.MANIFEST).read_text())
    proposed_path = args.artifacts / "harnesses.json"
    new_manifest = json.loads(proposed_path.read_text()) if proposed_path.is_file() else old_manifest
    delta = json.loads((args.artifacts / "delta.json").read_text())
    run_url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    result = publish(api, old, new, delta["errors"], delta["runs"],
                     default_branch=default, tested_sha=os.environ["GITHUB_SHA"], run_url=run_url,
                     old_manifest=old_manifest, new_manifest=new_manifest)
    print(json.dumps(result))


if __name__ == "__main__":
    raise SystemExit(main())
