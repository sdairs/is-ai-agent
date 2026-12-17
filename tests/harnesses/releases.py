"""Resolve public release selectors to exact, recorded build specifications."""
import base64
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.request
from urllib.parse import quote, urlsplit

VERSION = r"\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?"

# GitHub release asset harnesses (prebuilt Linux arm64 + x64 binaries/archives).
GITHUB_ASSET_REPOS = {
    "goose": {
        "repo": "aaif-goose/goose",
        "tag_prefix": "v",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "goose-aarch64-unknown-linux-musl.tar.gz"),
            "x64": ("x86_64", "goose-x86_64-unknown-linux-musl.tar.gz"),
        },
    },
    "vtcode": {
        "repo": "vinhnx/VTCode",
        "tag_prefix": "",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "vtcode-{version}-aarch64-unknown-linux-gnu.tar.gz"),
            "x64": ("x86_64", "vtcode-{version}-x86_64-unknown-linux-musl.tar.gz"),
        },
    },
    "fx": {
        "repo": "vercel-labs/fx",
        "tag_prefix": "v",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "fx-linux-aarch64.tar.gz"),
            "x64": ("x86_64", "fx-linux-x86_64.tar.gz"),
        },
    },
    "oh-my-pi": {
        "repo": "can1357/oh-my-pi",
        "tag_prefix": "v",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "omp-linux-arm64"),
            "x64": ("x86_64", "omp-linux-x64"),
        },
    },
    "mimo-code": {
        "repo": "XiaomiMiMo/MiMo-Code",
        "tag_prefix": "v",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "mimocode-linux-arm64.tar.gz"),
            "x64": ("x86_64", "mimocode-linux-x64.tar.gz"),
        },
    },
    "codewhale": {
        "repo": "codewhale-hq/Codewhale",
        "tag_prefix": "v",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "codew-linux-arm64"),
            "x64": ("x86_64", "codew-linux-x64"),
        },
    },
    "openhands": {
        "repo": "OpenHands/OpenHands-CLI",
        "tag_prefix": "",
        "allow_prerelease": False,
        "scan_releases": False,
        "assets": {
            "arm64": ("aarch64", "openhands-linux-arm64"),
            "x64": ("x86_64", "openhands-linux-x86_64"),
        },
    },
    "roo-code": {
        "repo": "RooCodeInc/Roo-Code",
        "tag_prefix": "cli-v",
        "allow_prerelease": True,
        "scan_releases": True,
        "assets": {
            "arm64": ("aarch64", "roo-cli-linux-arm64.tar.gz"),
            "x64": ("x86_64", "roo-cli-linux-x64.tar.gz"),
        },
    },
}

GITHUB_SOURCE_REPOS = {
    "hermes-agent": {"repo": "NousResearch/hermes-agent", "mode": "release"},
    "frontier-agent": {"repo": "ApodexAI/FrontierAgent", "mode": "head"},
}

EPHEMERAL_KEYS = ("npm_integrity", "release_tag")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def read_url(url, limit=16 * 1024 * 1024):
    if urlsplit(url).scheme != "https":
        raise ValueError("Release metadata must use HTTPS")
    headers = {"User-Agent": "is-ai-agent-harness-tests"}
    opener = urllib.request.build_opener()
    # The Actions token stays in the host resolver, never in a build or CLI.
    # Do not forward it to release assets, npm, raw content, or redirects.
    if urlsplit(url).hostname == "api.github.com":
        opener = urllib.request.build_opener(NoRedirect)
        if token := os.environ.get("GH_TOKEN"):
            headers["Authorization"] = "Bearer " + token
        elif shutil.which("gh"):
            # Use the existing CLI login locally without reading/exporting its
            # credential. Anonymous GitHub metadata requests are rate limited.
            parts = urlsplit(url)
            endpoint = parts.path.lstrip("/") + (f"?{parts.query}" if parts.query else "")
            result = subprocess.run(["gh", "api", endpoint],
                                    capture_output=True, timeout=60, check=False)
            if result.returncode or len(result.stdout) > limit:
                raise OSError("GitHub release metadata unavailable")
            return result.stdout
    with opener.open(urllib.request.Request(url, headers=headers), timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Release metadata exceeds limit")
    return data


def json_url(url):
    return json.loads(read_url(url))


def exact_version(value):
    if not isinstance(value, str) or not re.fullmatch(VERSION, value):
        raise ValueError("Expected an exact release version")
    return value


def release_asset(release, name):
    asset = next((a for a in release.get("assets", []) if a["name"] == name), None)
    if asset is None:
        raise ValueError(f"Missing release asset {name}")
    url = asset["browser_download_url"]
    if not url.startswith("https://github.com/") or urlsplit(url).query:
        raise ValueError("Unexpected release asset URL")
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        digest = "sha256:" + hashlib.sha256(read_url(url, 512 * 1024 * 1024)).hexdigest()
    return {"url": url, "sha256": digest.removeprefix("sha256:")}


def required_asset_names(harness, version):
    cfg = GITHUB_ASSET_REPOS[harness]
    return [
        (arch, target, template.format(version=version))
        for arch, (target, template) in cfg["assets"].items()
    ]


def has_all_assets(harness, release):
    cfg = GITHUB_ASSET_REPOS[harness]
    if release.get("draft"):
        return False
    if release.get("prerelease") and not cfg["allow_prerelease"]:
        return False
    tag = release.get("tag_name", "")
    prefix = cfg["tag_prefix"]
    if prefix and not tag.startswith(prefix):
        return False
    try:
        version = exact_version(tag[len(prefix):] if prefix else tag)
    except (KeyError, ValueError):
        return False
    available = {a.get("name") for a in release.get("assets", [])}
    return all(name in available for _, _, name in required_asset_names(harness, version))


def _resolve_github_source(harness, pinned, selector):
    cfg = GITHUB_SOURCE_REPOS[harness]
    repo = cfg["repo"]
    spec = copy.deepcopy(pinned)
    spec.pop("compatibility_versions", None)
    if cfg["mode"] == "release":
        if selector != "latest":
            raise ValueError(f"{harness} release tags and package versions differ; use latest or pinned source metadata")
        release = json_url(f"https://api.github.com/repos/{repo}/releases/latest")
        if release.get("draft") or release.get("prerelease"):
            raise ValueError("Expected a published stable GitHub release")
        tag = release["tag_name"]
        commit = json_url(f"https://api.github.com/repos/{repo}/commits/{quote(tag, safe='')}")["sha"]
        spec["release_tag"] = tag
    else:
        if selector != "latest":
            raise ValueError(f"{harness} tracks HEAD commits; use latest or pinned source metadata")
        default_branch = json_url(f"https://api.github.com/repos/{repo}")["default_branch"]
        commit = json_url(f"https://api.github.com/repos/{repo}/commits/{quote(default_branch, safe='')}")["sha"]
        tag = None
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source commit")
    project = read_url(f"https://raw.githubusercontent.com/{repo}/{commit}/pyproject.toml").decode()
    section = re.search(r"(?ms)^\[project\]\s*\n(.*?)(?=^\[|\Z)", project)[1]
    version = exact_version(re.search(r'^version\s*=\s*"([^"]+)"', section, re.M)[1])
    # Since 0.21.7 Hermes carries a 0.0.0 placeholder; the release version
    # reaches the runtime only via an install stamp.
    if version == "0.0.0" and tag is not None:
        version = exact_version(tag.removeprefix("v"))
    spec["version"] = version
    url = f"https://codeload.github.com/{repo}/tar.gz/{commit}"
    digest = (pinned["source"]["sha256"] if url == pinned.get("source", {}).get("url")
              else hashlib.sha256(read_url(url, 512 * 1024 * 1024)).hexdigest())
    spec["source"] = {"url": url, "sha256": digest}
    return spec


def _resolve_grok_build(pinned, selector):
    spec = copy.deepcopy(pinned)
    spec.pop("compatibility_versions", None)
    if selector == "latest":
        version = exact_version(read_url("https://x.ai/cli/stable").decode().strip())
    else:
        version = exact_version(selector)
    spec["version"] = version
    spec["assets"] = {}
    for arch, target in [("arm64", "aarch64"), ("x64", "x86_64")]:
        url = f"https://x.ai/cli/grok-{version}-linux-{target}"
        existing = pinned.get("assets", {}).get(arch, {})
        if existing.get("url") == url and re.fullmatch(r"[0-9a-f]{64}", existing.get("sha256", "")):
            sha256 = existing["sha256"]
        else:
            sha256 = hashlib.sha256(read_url(url, 512 * 1024 * 1024)).hexdigest()
        spec["assets"][arch] = {"url": url, "sha256": sha256, "arch": target}
    return spec


def _resolve_pypi(pinned, selector):
    spec = copy.deepcopy(pinned)
    spec.pop("compatibility_versions", None)
    package = quote(spec["package"], safe="")
    url = (f"https://pypi.org/pypi/{package}/json" if selector == "latest"
           else f"https://pypi.org/pypi/{package}/{quote(selector, safe='')}/json")
    metadata = json_url(url)
    version = exact_version(metadata["info"]["version"])
    if selector != "latest" and version != selector:
        raise ValueError("Resolved PyPI release differs from requested version")
    spec["version"] = version
    return spec


def resolve(harness, pinned, selector="latest"):
    """Keep the reviewed detection contract; replace only release metadata."""
    spec = copy.deepcopy(pinned)
    spec.pop("compatibility_versions", None)
    if selector != "latest":
        exact_version(selector)
    if harness in GITHUB_SOURCE_REPOS:
        return _resolve_github_source(harness, pinned, selector)
    if harness == "grok-build":
        return _resolve_grok_build(pinned, selector)
    if spec.get("registry") == "pypi":
        return _resolve_pypi(pinned, selector)
    if harness in GITHUB_ASSET_REPOS:
        cfg = GITHUB_ASSET_REPOS[harness]
        repo = cfg["repo"]
        prefix = cfg["tag_prefix"]
        if selector == "latest" and cfg["scan_releases"]:
            recent = json_url(f"https://api.github.com/repos/{repo}/releases?per_page=30")
            release = next((r for r in recent if has_all_assets(harness, r)), None)
            if release is None:
                raise ValueError(f"No complete release assets found for {harness}")
        else:
            tag = prefix + selector
            suffix = "latest" if selector == "latest" else "tags/" + quote(tag, safe="")
            release = json_url(f"https://api.github.com/repos/{repo}/releases/{suffix}")
            if release.get("draft") or (selector == "latest" and release.get("prerelease") and not cfg["allow_prerelease"]):
                raise ValueError("Expected a published stable GitHub release")
            if selector == "latest" and not has_all_assets(harness, release):
                # A newly published release can briefly lack target CLI archives
                # (e.g. Goose ACP-only publish before musl tarballs upload).
                # Fall back to the newest complete stable release.
                recent = json_url(f"https://api.github.com/repos/{repo}/releases?per_page=10")
                complete = next((r for r in recent if has_all_assets(harness, r)), None)
                if complete is None:
                    raise ValueError(f"No complete stable release assets found for {harness}")
                release = complete
        tag_name = release["tag_name"]
        version = exact_version(tag_name[len(prefix):] if prefix and tag_name.startswith(prefix) else tag_name)
        if selector != "latest" and version != selector:
            raise ValueError("Resolved release differs from requested version")
        spec["version"] = version
        spec["assets"] = {}
        for arch, target, name in required_asset_names(harness, version):
            spec["assets"][arch] = {**release_asset(release, name), "arch": target}
        spec["release_tag"] = tag_name
        return spec

    # Default: npm registry
    package = quote(spec["package"], safe="")
    metadata = json_url(f"https://registry.npmjs.org/{package}/{quote(selector, safe='')}")
    spec["version"] = exact_version(metadata["version"])
    if selector != "latest" and spec["version"] != selector:
        raise ValueError("Resolved release differs from requested version")
    # The installer checks this metadata again; npm verifies the download.
    integrity = metadata["dist"]["integrity"]
    if not re.fullmatch(r"sha512-[A-Za-z0-9+/=]+", integrity):
        raise ValueError("Unexpected npm integrity metadata")
    spec["npm_integrity"] = integrity
    if harness == "junie":
        content = json_url("https://api.github.com/repos/JetBrains/junie/contents/update-info.jsonl")
        info = base64.b64decode(content["content"]).decode()
        build = spec["version"].removesuffix(".0")
        record = next(json.loads(line) for line in info.splitlines()
                      if json.loads(line).get("version") == build)
        marketing = record["marketing"]
        if not re.fullmatch(r"[0-9.]+", marketing):
            raise ValueError("Unexpected Junie version label")
        spec["reported_version"] = f"{marketing} ({build})"
    return spec


def manifest_entry(resolved, base=None):
    """Build a clean harnesses.json entry from a resolved release spec."""
    entry = copy.deepcopy(resolved)
    for key in EPHEMERAL_KEYS:
        entry.pop(key, None)
    if base and "compatibility_versions" in base:
        entry["compatibility_versions"] = copy.deepcopy(base["compatibility_versions"])
    return entry


def pinned_spec(spec, version):
    """Select an explicitly reviewed compatibility case without network access."""
    exact_version(version)
    if version == spec["version"]:
        return copy.deepcopy(spec)
    extra = next((x for x in spec.get("compatibility_versions", []) if x["version"] == version), None)
    if extra is not None:
        for metadata in ("source", "assets", "reported_version"):
            if metadata in spec and metadata not in extra:
                raise ValueError("Compatibility case needs matching release metadata")
        return {**copy.deepcopy(spec), **copy.deepcopy(extra)}
    if any(key in spec for key in ("assets", "source", "reported_version")):
        raise ValueError("This adapter needs matching release metadata; update its manifest entry instead")
    return {**copy.deepcopy(spec), "version": version}


def matrix(harnesses):
    cases = []
    for name, spec in harnesses.items():
        versions = [spec["version"], *(x["version"] for x in spec.get("compatibility_versions", []))]
        if len(versions) != len(set(versions)):
            raise ValueError("Duplicate compatibility version")
        for version in versions:
            pinned_spec(spec, version)
            cases.append({"harness": name, "version": version})
    return {"include": cases}
