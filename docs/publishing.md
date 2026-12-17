# Publishing & Releasing `is-ai-agent`

`is-ai-agent` is released in **lockstep** across all 7 language ecosystems (Rust, Go, JavaScript/TypeScript, Python, Java 17, C#/.NET, C++17), plus prebuilt CLI binaries and the Homebrew tap. Every release tag `vX.Y.Z` corresponds to the exact version in the root [`VERSION`](../VERSION) file and every language manifest.

---

## Release workflow

### 1. Bump versions across all manifests

```sh
python3 scripts/bump-version.py X.Y.Z
```

This updates `VERSION` and every language manifest (`Cargo.toml`, `js/package.json`, `js/package-lock.json`, `python/pyproject.toml`, `java/pom.xml`, `csharp/src/IsAiAgent/IsAiAgent.csproj`, `CMakeLists.txt`, `cpp/CMakeLists.txt`, and any versioned documentation snippets).

### 2. Verify locally before tagging

```sh
python3 scripts/generate.py --check
python3 scripts/check-versions.py
python3 scripts/sync-agents-doc.py --check
python3 scripts/conformance.py
python3 scripts/check-packages.py
```

If you changed `spec/rules.json`, regenerate all 7 targets first with `python3 scripts/generate.py` and refresh `docs/agents.md` with `python3 scripts/sync-agents-doc.py`.

### 3. Commit, tag, and publish a GitHub Release

```sh
git add -A
git commit -m "chore: release vX.Y.Z"
git push origin main

git tag vX.Y.Z
git push origin vX.Y.Z

gh release create vX.Y.Z --generate-notes
```

Publishing the GitHub Release triggers [`.github/workflows/release.yml`](../.github/workflows/release.yml), which executes:

1. **`prepare`** — resolves the release tag/targets and fails fast if `--tag vX.Y.Z` does not match `VERSION`/all manifests or if generated files are stale.
2. **`verify` + `build-binaries` (parallel)** — `verify` runs every language's native test suite, verifies `docs/agents.md`, runs the 7-language conformance suite (`spec/conformance.json` + `tests/harnesses/inventory/observed.json`), and validates package contents across all 7 languages. In parallel (with read-only permissions and `dry-run: true`), `build-binaries` compiles all 6 Rust CLI target archives + `.sha256` checksums across 4 pinned OS runners (`ubuntu-24.04`, `ubuntu-24.04-arm`, `macos-26`, `windows-2025`).
3. **`upload-binaries`** — once both `verify` and `build-binaries` succeed, verifies all 6 archives against their `.sha256` checksums and attaches them to the GitHub Release.
4. **`cpp-release-asset`** — once `verify` succeeds, attaches `is_ai_agent.hpp` and `is_ai_agent.hpp.sha256` to the GitHub Release.
5. **`publish-*` (parallel, `environment: release`)** — once `verify` succeeds, idempotently publishes to crates.io, npm, PyPI, Go module proxy, NuGet, and Maven Central.
6. **`homebrew`** — updates `Formula/is-ai-agent.rb` in `sdairs/homebrew-tap` once `verify` and CLI binary uploads succeed.

### 4. Retrying individual publish targets

Every publish job is **idempotent**: it checks the target registry first and skips cleanly if `X.Y.Z` is already live.

If one registry fails (for example, a transient outage or credentials added after the initial release), re-run only the needed target(s) via `workflow_dispatch`:

```sh
# Retry npm and PyPI only
gh workflow run release.yml \
  -f tag=vX.Y.Z \
  -f publish_targets=npm,pypi
```

Supported `publish_targets` values: `all` (default), or any comma-separated subset of:

`binaries`, `cpp`, `crates`, `npm`, `pypi`, `go`, `nuget`, `maven`, `homebrew`

> [!NOTE]
> When re-running `binaries` via `workflow_dispatch`, pass `--ref vX.Y.Z` so `taiki-e/upload-rust-binary-action` resolves the release tag from `GITHUB_REF`:
> `gh workflow run release.yml --ref vX.Y.Z -f tag=vX.Y.Z -f publish_targets=binaries`

---

## One-time registry & OIDC setup checklist

Configure the items below once per repository. Prefer OIDC **Trusted Publishing** (zero long-lived tokens) wherever the registry supports it.

### 1. GitHub Actions `release` environment

All publish jobs run under `environment: release`.

1. Open **Repository Settings → Environments → New environment** and name it `release`.
2. Optionally configure **Deployment branches and tags** to allow tags matching `v*` (and `main` if you want to dispatch retries from `main`), and optionally enable required reviewers.
3. Store any registry secrets below (`CARGO_REGISTRY_TOKEN`, `NUGET_API_KEY`, `MAVEN_*`, optional `NPM_TOKEN`) as **Environment secrets** on `release` (or repository secrets).

### 2. npm (`@sdairs/is-ai-agent`)

> [!IMPORTANT]
> Unscoped `is-ai-agent` on npm is already owned by another author, so this monorepo publishes under the scoped package name **`@sdairs/is-ai-agent`** (`"publishConfig": { "access": "public" }`).

1. Sign in to [npmjs.com](https://www.npmjs.com/) as `sdairs` (or run `npm adduser` locally).
2. **Initial package bootstrap** (npm Trusted Publishers are configured per existing package on npmjs.com):
   - Either publish the first release once locally (`cd js && npm ci && npm run build && npm publish --access public`) or temporarily add an automation `NPM_TOKEN` secret to the `release` environment for the first publish.
3. Configure **npm Trusted Publishing (OIDC)** on the `@sdairs/is-ai-agent` package page (**Settings → Trusted Publisher → GitHub Actions**):
   - **Organization or user**: `sdairs`
   - **Repository**: `is-ai-agent`
   - **Workflow filename**: `release.yml`
   - **Environment name**: `release`
4. Once Trusted Publishing is configured, remove `NPM_TOKEN` (if added). `release.yml` ensures npm is `>= 11.5.1` (already bundled with Node 24, upgrading within `^11.5.1` only if needed), sets `permissions: { contents: read, id-token: write }`, and runs `npm publish --provenance --access public`. If `NPM_TOKEN` is set, `release.yml` falls back to token auth automatically.

### 3. PyPI (`is-ai-agent`)

PyPI supports **Pending Trusted Publishers**, so even the very first release requires **zero secrets**.

1. Sign in to [pypi.org](https://pypi.org/) and open **Your projects → Publishing → Add a new pending publisher**.
2. Fill in:
   - **PyPI Project Name**: `is-ai-agent`
   - **Owner**: `sdairs`
   - **Repository name**: `is-ai-agent`
   - **Workflow name**: `release.yml`
   - **Environment name**: `release`
3. Save. `publish-pypi` builds `python/dist` with `uv build` and publishes using `pypa/gh-action-pypi-publish@release/v1` with `id-token: write`.

### 4. crates.io (`is-ai-agent`)

- **Existing setup**: `CARGO_REGISTRY_TOKEN` secret (scoped to `publish-update` for `is-ai-agent`) is used by `cargo publish --locked`.
- **Optional upgrade**: crates.io also supports OIDC Trusted Publishing (`sdairs/is-ai-agent`, workflow `release.yml`, environment `release`) if you want to retire `CARGO_REGISTRY_TOKEN` in the future.

### 5. Go (`github.com/sdairs/is-ai-agent`)

- **Zero secrets required.** Because `go.mod` lives at the repository root, pushing tag `vX.Y.Z` automatically publishes the Go module.
- `publish-go` warms `https://proxy.golang.org/github.com/sdairs/is-ai-agent/@v/vX.Y.Z.info` immediately after release so `go get` and `pkg.go.dev` index the new version right away.

### 6. NuGet (`IsAiAgent`)

`publish-nuget` uses **NuGet.org OIDC Trusted Publishing** via `NuGet/login@v1` (`user: sdairs`, zero stored secrets) with an optional `NUGET_API_KEY` fallback.

1. Sign in to [nuget.org](https://www.nuget.org/) and open **Account → Trusted Publishing**.
2. Create a policy:
   - **Repository Owner**: `sdairs`
   - **Repository**: `is-ai-agent`
   - **Workflow File**: `release.yml`
   - **Environment**: `release`
   - **Glob Patterns and Packages**: `IsAiAgent`
3. `dotnet nuget push` automatically pushes the accompanying `.snupkg` symbol package alongside the `.nupkg`.

### 7. Maven Central (`io.github.sdairs:is-ai-agent`)

`java/pom.xml` is preconfigured with `maven-source-plugin`, `maven-javadoc-plugin`, `maven-gpg-plugin`, and `central-publishing-maven-plugin` (`<publishingServerId>sonatype-central</publishingServerId>`).

1. Sign in to [central.sonatype.com](https://central.sonatype.com/) using GitHub and verify the **`io.github.sdairs`** namespace.
2. Open **Account → Generate User Token** and save the generated credentials in the `release` environment as:
   - **`MAVEN_CENTRAL_USERNAME`**
   - **`MAVEN_CENTRAL_PASSWORD`**
3. Generate a GPG signing key (if you do not already have one) and publish its public key to `keys.openpgp.org` and `keyserver.ubuntu.com`:
   ```sh
   gpg --full-generate-key
   gpg --keyserver keys.openpgp.org --send-keys <KEY_ID>
   gpg --keyserver keyserver.ubuntu.com --send-keys <KEY_ID>
   gpg --armor --export-secret-keys <KEY_ID>
   ```
4. Store the armored private key and passphrase in the `release` environment as:
   - **`MAVEN_GPG_PRIVATE_KEY`**
   - **`MAVEN_GPG_PASSPHRASE`** (leave empty if the key has no passphrase)
5. Until these secrets are configured, `publish-maven` logs a skip notice and exits cleanly without blocking other ecosystems.
6. `<autoPublish>true</autoPublish>` is enabled in `java/pom.xml`, so validated bundles publish to Maven Central automatically without manual portal approval.

### 8. C++17 (`is_ai_agent.hpp` & CMake `FetchContent`)

- **Zero secrets required.** Every GitHub Release automatically:
  - Exposes `vX.Y.Z` for CMake `FetchContent` (`is_ai_agent::is_ai_agent`).
  - Attaches the amalgamated single header `is_ai_agent.hpp` and its SHA-256 checksum `is_ai_agent.hpp.sha256` via `cpp-release-asset`.
- **Optional downstream registries**:
  - **vcpkg**: submit a header-only port (`vcpkg.json` + `portfile.cmake` installing `cpp/include/is_ai_agent`) to `microsoft/vcpkg`.
  - **Conan Center**: submit a `conanfile.py` header-only recipe (`package_type = "header-library"`) to `conan-io/conan-center-index`.

### 9. Homebrew (`sdairs/homebrew-tap`)

- **Existing setup**: `HOMEBREW_TAP_TOKEN` (PAT or fine-grained token with write access to `sdairs/homebrew-tap`) updates `Formula/is-ai-agent.rb` using `scripts/render-homebrew-formula.py` and the `.sha256` release checksums.
- If `HOMEBREW_TAP_TOKEN` is unset, the `homebrew` job skips cleanly.
