// Public, version-pinned packages only. This runs during the isolated build.
import {
  chmodSync,
  cpSync,
  existsSync,
  mkdirSync,
  readFileSync,
  rmSync,
  symlinkSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";

const [pkg, version] = process.argv.slice(2);
const manifest = JSON.parse(readFileSync("/opt/harnesses.json"));
const entry = Object.entries(manifest).find(([, s]) => s.package === pkg);
const [harness, spec] = entry ?? [null, null];

function ensureUv() {
  if (existsSync("/opt/uv/bin/uv")) return;
  execFileSync("apt-get", ["update"], { stdio: "inherit" });
  execFileSync("apt-get", ["install", "-y", "--no-install-recommends", "python3", "python3-venv", "git"], { stdio: "inherit" });
  execFileSync("python3", ["-m", "venv", "/opt/uv"]);
  execFileSync("/opt/uv/bin/pip", ["install", "--no-cache-dir", "uv==0.13.5"], { stdio: "inherit" });
}

async function downloadVerified(url, sha256) {
  let response;
  for (let attempt = 1; attempt <= 4; attempt += 1) {
    response = await fetch(url);
    if (response.ok) break;
    const retryable = response.status === 429 || response.status >= 500;
    if (!retryable || attempt === 4) {
      throw new Error(`Release download failed (${response.status})`);
    }
    const retryAfter = Number.parseInt(response.headers.get("retry-after") ?? "", 10);
    const delaySec = Number.isFinite(retryAfter) && retryAfter > 0
      ? Math.min(retryAfter, 30)
      : Math.min(2 ** attempt, 16);
    await new Promise((resolve) => setTimeout(resolve, delaySec * 1000));
  }
  const data = Buffer.from(await response.arrayBuffer());
  if (createHash("sha256").update(data).digest("hex") !== sha256) {
    throw new Error("Release checksum mismatch");
  }
  return data;
}

if (spec?.source) {
  if (version !== spec.version) throw new Error("Unsupported source release build");
  const data = await downloadVerified(spec.source.url, spec.source.sha256);
  writeFileSync("/tmp/release.tar.gz", data);
  mkdirSync(`/opt/${harness}`, { recursive: true });
  execFileSync("tar", ["xzf", "/tmp/release.tar.gz", "--strip-components=1", "-C", `/opt/${harness}`]);
  unlinkSync("/tmp/release.tar.gz");
  ensureUv();
  const py = spec.python ?? "3.12";
  const venv = `/opt/${harness}-venv`;
  const uvEnv = { ...process.env, UV_PYTHON_INSTALL_DIR: "/opt/uv-python", UV_NO_CACHE: "1" };
  execFileSync("/opt/uv/bin/uv", ["venv", "--python", py, venv], { stdio: "inherit", env: uvEnv });
  // `uv pip install` ignores `[tool.uv].override-dependencies` in pyproject.toml
  // (used by Hermes to resolve Pillow/cryptography version pins); forward them
  // into an explicit `--override` file when present.
  execFileSync(`${venv}/bin/python`, ["-c", [
    "import pathlib, tomllib",
    `d = tomllib.loads(pathlib.Path('/opt/${harness}/pyproject.toml').read_text())`,
    "overrides = d.get('tool', {}).get('uv', {}).get('override-dependencies', [])",
    "pathlib.Path('/tmp/uv-overrides.txt').write_text('\\n'.join(overrides) + ('\\n' if overrides else ''))",
  ].join("; ")], { stdio: "inherit" });
  const pipArgs = ["pip", "install", "--python", `${venv}/bin/python`];
  if (readFileSync("/tmp/uv-overrides.txt", "utf8").trim()) {
    pipArgs.push("--override", "/tmp/uv-overrides.txt");
  }
  pipArgs.push("-e", `/opt/${harness}`);
  execFileSync("/opt/uv/bin/uv", pipArgs, { stdio: "inherit", env: uvEnv });
  unlinkSync("/tmp/uv-overrides.txt");
  if (harness === "hermes-agent") {
    // Newer Hermes source archives report their version only through the stamp
    // upstream packagers write; without one, `hermes --version` is unknown.
    const stamp = "/opt/hermes-agent/scripts/write_install_stamp.py";
    if (existsSync(stamp)) {
      const commit = spec.source.url.match(/\/tar\.gz\/([0-9a-f]{40})$/)?.[1];
      if (!commit) throw new Error("Hermes source commit unavailable");
      execFileSync(`${venv}/bin/python`, [stamp, "--output", "/opt/hermes-agent/install-stamp.json",
        "--commit", commit, "--base-version", version, "--distance", "0", "--source", "local",
        "--update-mechanism", "external"], { stdio: "inherit" });
    }
  }
  symlinkSync(`${venv}/bin/${spec.executable}`, `/usr/local/bin/${spec.executable}`);
} else if (spec?.registry === "pypi") {
  ensureUv();
  const py = spec.python ?? "3.12";
  const venv = `/opt/${harness}-venv`;
  const uvEnv = { ...process.env, UV_PYTHON_INSTALL_DIR: "/opt/uv-python", UV_NO_CACHE: "1" };
  execFileSync("/opt/uv/bin/uv", ["venv", "--python", py, venv], { stdio: "inherit", env: uvEnv });
  execFileSync("/opt/uv/bin/uv", ["pip", "install", "--python", `${venv}/bin/python`, `${pkg}==${version}`],
    { stdio: "inherit", env: uvEnv });
  symlinkSync(`${venv}/bin/${spec.executable}`, `/usr/local/bin/${spec.executable}`);
} else if (spec?.assets) {
  const asset = spec.assets[process.arch];
  if (!asset || version !== spec.version) throw new Error(`Unsupported ${harness} release build`);
  const url = asset.url ?? (harness === "goose"
    ? `https://github.com/aaif-goose/goose/releases/download/v${version}/goose-${asset.arch}-unknown-linux-musl.tar.gz`
    : null);
  if (!url) throw new Error(`Missing download URL for ${harness}`);
  const data = await downloadVerified(url, asset.sha256);
  if (url.endsWith(".tar.gz")) {
    writeFileSync("/tmp/release.tar.gz", data);
    if (harness === "goose") {
      execFileSync("tar", ["xzf", "/tmp/release.tar.gz", "-C", "/usr/local/bin"]);
    } else if (harness === "vtcode") {
      mkdirSync("/opt/vtcode", { recursive: true });
      execFileSync("tar", ["xzf", "/tmp/release.tar.gz", "--strip-components=1", "-C", "/opt/vtcode"]);
      symlinkSync("/opt/vtcode/vtcode", "/usr/local/bin/vtcode");
    } else if (harness === "roo-code") {
      // Roo's ExecaTerminalProcess uses ps-tree, which spawns `ps` (not in bookworm-slim).
      execFileSync("apt-get", ["update"], { stdio: "inherit" });
      execFileSync("apt-get", ["install", "-y", "--no-install-recommends", "procps"], { stdio: "inherit" });
      rmSync("/var/lib/apt/lists", { recursive: true, force: true });
      mkdirSync("/opt/roo-code", { recursive: true });
      execFileSync("tar", ["xzf", "/tmp/release.tar.gz", "--strip-components=1", "-C", "/opt/roo-code"]);
      // Upstream Roo CLI tarballs omit runtime npm dependencies while bundling
      // node_modules/@vscode/ripgrep; preserve @vscode across npm install.
      const vscodeDir = "/opt/roo-code/node_modules/@vscode";
      const hasVscode = existsSync(vscodeDir);
      if (hasVscode) cpSync(vscodeDir, "/tmp/roo-vscode", { recursive: true });
      execFileSync("npm", ["install", "--omit=dev", "--no-audit", "--no-fund"],
        { cwd: "/opt/roo-code", stdio: "inherit" });
      if (hasVscode) {
        mkdirSync("/opt/roo-code/node_modules", { recursive: true });
        cpSync("/tmp/roo-vscode", vscodeDir, { recursive: true });
        rmSync("/tmp/roo-vscode", { recursive: true, force: true });
      }
      execFileSync("npm", ["cache", "clean", "--force"], { stdio: "inherit" });
      symlinkSync("/opt/roo-code/bin/roo", "/usr/local/bin/roo");
    } else {
      mkdirSync(`/opt/${harness}`, { recursive: true });
      execFileSync("tar", ["xzf", "/tmp/release.tar.gz", "-C", `/opt/${harness}`]);
      chmodSync(`/opt/${harness}/${spec.executable}`, 0o755);
      symlinkSync(`/opt/${harness}/${spec.executable}`, `/usr/local/bin/${spec.executable}`);
    }
    unlinkSync("/tmp/release.tar.gz");
  } else {
    writeFileSync(`/usr/local/bin/${spec.executable}`, data, { mode: 0o755 });
    chmodSync(`/usr/local/bin/${spec.executable}`, 0o755);
  }
} else {
  const npmSpec = Object.values(manifest).find(s => s.package === pkg && s.version === version);
  if (npmSpec?.npm_integrity) {
    const integrity = JSON.parse(execFileSync("npm", ["view", `${pkg}@${version}`, "dist.integrity", "--json"], { encoding: "utf8" }));
    if (integrity !== npmSpec.npm_integrity) throw new Error("Resolved npm release integrity changed");
  }
  const npmArgs = ["install", "--global"];
  if (npmSpec?.npm_ignore_scripts) npmArgs.push("--ignore-scripts");
  npmArgs.push(`${pkg}@${version}`);
  execFileSync("npm", npmArgs, { stdio: "inherit" });
  execFileSync("npm", ["cache", "clean", "--force"], { stdio: "inherit" });
  if (pkg === "@jetbrains/junie") {
    execFileSync("usermod", ["--home", "/tmp", "node"]);
    cpSync("/root/.local/share/junie", "/opt/junie", { recursive: true });
    cpSync("/root/.local/bin/junie", "/opt/junie-shim");
    chmodSync("/opt/junie-shim", 0o755);
    unlinkSync("/usr/local/bin/junie");
    writeFileSync("/usr/local/bin/junie", '#!/bin/sh\nexport JUNIE_DATA=/opt/junie\nexec /opt/junie-shim "$@"\n', { mode: 0o755 });
  }
}
