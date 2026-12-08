# is-ai-agent

[![crates.io](https://img.shields.io/crates/v/is-ai-agent.svg)](https://crates.io/crates/is-ai-agent)
[![docs.rs](https://docs.rs/is-ai-agent/badge.svg)](https://docs.rs/is-ai-agent)
[![CI](https://github.com/sdairs/is-ai-agent/actions/workflows/harness-tests.yml/badge.svg)](https://github.com/sdairs/is-ai-agent/actions/workflows/harness-tests.yml)
[![MSRV](https://img.shields.io/badge/MSRV-1.85-blue.svg)](https://www.rust-lang.org)
[![License](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue.svg)](#license)
[![Dependencies](https://img.shields.io/badge/default%20deps-0-brightgreen.svg)](Cargo.toml)

Detect whether a CLI or script is being run by an AI coding agent — and identify which one, its session ID, and its active W3C trace context. Follows the [`AI_AGENT` environment variable proposal](https://github.com/agentsmd/agents.md/issues/136) (with legacy `AGENT` fallback).

- **Adapt CLI output automatically** — drop spinners, pagers, and interactive prompts; emit structured errors or JSON when an agent is driving.
- **Correlate sessions & traces** — attach `agent.id`, `agent.scoped_session_id()`, and W3C `traceparent` to outbound requests, logs, or telemetry.
- **Works everywhere** — use as a lightweight Rust crate (zero default dependencies, `#![no_std]` + `alloc`, `#![forbid(unsafe_code)]`) or as a standalone binary in shell scripts, git hooks, and CI.

**79 supported agents** · **31 session ID sources** · **W3C `traceparent` support** · **Zero default dependencies** · **`#![no_std]` + `alloc`** · **`#![forbid(unsafe_code)]`** · **Verified weekly against real CLIs in Docker**

## Quickstart (Rust)

```sh
cargo add is-ai-agent
```

Or add to `Cargo.toml` (optional `serde` feature adds `Serialize`/`Deserialize` while keeping zero default dependencies; disable default features for `#![no_std]` + `alloc`):

```toml
[dependencies]
is-ai-agent = "0.8"
# is-ai-agent = { version = "0.8", features = ["serde"] }
# is-ai-agent = { version = "0.8", default-features = false }
```

```rust
use is_ai_agent::{detect, is_ai_agent};

if is_ai_agent() {
    // disable spinners, pagers, and interactive prompts
}

if let Some(agent) = detect() {
    eprintln!("running under {} ({})", agent.name, agent.id.as_str());

    if let Some(session) = agent.scoped_session_id() {
        eprintln!("session: {session}"); // e.g. "claude-code:<id>"
    }
    if let Some(trace_id) = agent.trace_id() {
        eprintln!("trace: {trace_id}");
    }
}
```

## Command-line tool

### Install

```sh
# Shell installer (macOS / Linux)
curl -fsSL https://raw.githubusercontent.com/sdairs/is-ai-agent/main/install.sh | sh

# mise
mise use -g github:sdairs/is-ai-agent

# Cargo
cargo binstall is-ai-agent   # or: cargo install is-ai-agent
```

Prebuilt binaries for Linux (musl `x86_64`/`aarch64`), macOS (`x86_64`/`aarch64`), and Windows (`x86_64`/`aarch64`) are attached to every [GitHub Release](https://github.com/sdairs/is-ai-agent/releases).

### Shell usage

Silent by default — answers via exit code so it composes directly with shell conditionals:

```sh
if is-ai-agent; then echo "running under an agent"; fi
if is-ai-agent --is claude-code --is cowork; then echo "running under Claude"; fi

agent=$(is-ai-agent -o) && echo "agent: $agent"
is-ai-agent -o json | jq .
is-ai-agent --explain
is-ai-agent --from-env0 -o json < /proc/$$/environ
```

| Exit | Meaning |
| --- | --- |
| `0` | An AI agent was detected (or matched `--is` / `--known` filters) |
| `1` | No matching AI agent was detected |
| `2` | Usage error |

`-o, --output [<FORMAT>]` prints details to stdout without changing the exit status (bare `-o` defaults to `id`):

| Format | Agent detected | No agent |
| --- | --- | --- |
| `id` (default) | `claude-code` | _(nothing)_ |
| `name` | `Claude Code` | _(nothing)_ |
| `text` | `Claude Code (claude-code) detected via env CLAUDECODE=1` | `no AI agent detected` |
| `json` | Stable JSON object (schema below) | Same keys, `null` values |
| `session-id` | Opaque session/thread/run ID | _(nothing)_ |
| `trace-id` | W3C 32-hex trace ID | _(nothing)_ |
| `signal` | `env CLAUDECODE=1` / `file /opt/.devin` | _(nothing)_ |

Other flags:

- `--explain` — show primary agent, session/trace metadata, all matched signals, nested agents, and ignored near-miss env vars (add `-o json` for JSON)
- `--all` — emit all detected agents in priority order (JSON array with `-o json`)
- `--is <AGENT>` — exit `0` only if the detected agent matches `<AGENT>` (repeatable; accepts slugs and aliases)
- `--known` — exclude `AgentId::Unknown` fallbacks (`AGENT=1`, unrecognized `AI_AGENT`)
- `--list` — list all 79 canonical agent slugs (or full JSON catalog with `-o json`)
- `--from-env0` — read NUL-delimited `KEY=VALUE\0` entries from stdin (`env -0` or `/proc/$PID/environ`)
- `--no-fs` — skip filesystem marker checks (`/opt/.devin`)
- `-q, --quiet` — suppress stdout output

JSON output schema (`signal` is `{"type":"file","path":"/opt/.devin"}` for filesystem signals):

```json
{
  "detected": true,
  "id": "claude-code",
  "name": "Claude Code",
  "signal": { "type": "env", "name": "CLAUDECODE", "value": "1" },
  "session_id": null,
  "trace_id": null,
  "traceparent": null
}
```

## Recipes

### Testing your CLI inside an AI agent

Running `cargo test` inside Claude Code, Cursor, or Codex leaks ambient agent variables into CLI integration test subprocesses, causing human-mode tests to silently execute in agent mode. `scrub_command` removes only detection and session variables without wiping `PATH`, `HOME`, or `TMPDIR`, and `impersonate_command` scrubs and injects a deterministic `AI_AGENT` value:

```rust
use std::process::Command;
use is_ai_agent::{AgentId, impersonate_command, scrub_command};

let mut human_cmd = Command::new(env!("CARGO_BIN_EXE_my-cli"));
scrub_command(&mut human_cmd);

let mut agent_cmd = Command::new(env!("CARGO_BIN_EXE_my-cli"));
impersonate_command(&mut agent_cmd, AgentId::ClaudeCode);
```

### Inspecting nested agents & debugging

When one agent runs inside another (for example, Claude Code inside a Cursor terminal), `is-ai-agent --explain` shows the winning identity, every matched signal, nested matches, and near-miss variables that were ignored:

```text
primary: Claude Code (claude-code) via env CLAUDECODE=1
session_id: c3bb91d6-b133-4b8f-8ef5-7b4824bf9e00
trace_id: 0af7651916cd43dd8448eb211c80319c (sampled=true)
all_matches:
  - Claude Code (claude-code) via env CLAUDECODE=1
  - Cursor (cursor) via env CURSOR_AGENT=1
signals:
  - [tool_env] claude-code via env CLAUDECODE=1
  - [tool_env] claude-code via env CLAUDE_CODE_SESSION_ID=c3bb91d6-b133-4b8f-8ef5-7b4824bf9e00
  - [tool_env] cursor via env CURSOR_AGENT=1
ignored:
  - AGENT=false (explicitly falsy generic value)
```

In Rust, call `detect_all()` to get every distinct matched `Agent` in priority order, or `explain()` for the full `DetectionReport`.

### Testing against captured environments

Use `Detector::from_env` with a `HashMap`, `BTreeMap`, slice/array of `(&str, &str)`, or closure — filesystem checks are disabled by default for captured maps, or disable them on live inspection with `.no_filesystem()`:

```rust
use is_ai_agent::{AgentId, Detector};

let agent = Detector::from_env([("AI_AGENT", "goose")]).detect().unwrap();
assert_eq!(agent.id, AgentId::Goose);

let report = Detector::process().no_filesystem().explain();
```

## Detection order

1. **Standard `AI_AGENT`, then legacy `AGENT`** — when the value names a known agent (including `@version` and `_<digit>...` suffixes). Blank and falsy values (`0`, `false`, `no`, `off`) are ignored and do not suppress lower rules.
2. **Tool-specific environment variables** — priority-ordered to disambiguate forks, compatibility shims, and outer sandboxes (e.g., Amp/CodeBuddy/Qoder/Droid before Claude Code; Qwen Code/veCLI before Gemini CLI; Kilo/MiMo before OpenCode; outer VMs and terminals last).
3. **Filesystem markers** — `/opt/.devin`.
4. **Generic fallback** — an unrecognized nonblank `AI_AGENT` name or bare truthy `AI_AGENT` / `AGENT` (`1`, `true`, `yes`, `on`) resolves to `AgentId::Unknown`. Unrecognized legacy `AGENT` values (like `AGENT=jenkins-01`) are ignored.

> [!NOTE]
> Detection provides **cooperative attribution**, not a security boundary. Inherited environment markers do not prove that a model initiated a specific command, and no match does not prove a human caller. Detection identifies the harness, not the underlying model.

See the [full detection reference](docs/detection.md) for every marker predicate, precedence rule, and intentional exclusion.

## Session IDs & W3C Trace Context

### Session id

`Agent::session_id` extracts an opaque harness-provided correlation ID across **31 supported harnesses** (such as `CLAUDE_CODE_SESSION_ID`, `CODEX_THREAD_ID`, `CURSOR_CONVERSATION_ID`, `AMP_CURRENT_THREAD_ID`, and `OPENCODE_SESSION_ID`). Use `agent.scoped_session_id()` (`"<slug>:<session_id>"`) to avoid cross-harness collisions. Values are read fresh on every call with no caching; lifetimes (conversation, thread, task, or run) vary by harness. See [`docs/detection.md#session-id`](docs/detection.md#session-id) for the full table and lifecycle notes.

### Trace context

When a harness propagates OpenTelemetry [W3C Trace Context](https://www.w3.org/TR/trace-context/) via `TRACEPARENT` (e.g., Claude Code and Qwen Code), `Agent::traceparent` exposes the raw header for downstream forwarding, while `agent.trace_id()`, `agent.parent_id()`, and `agent.trace_sampled()` parse the validated fields. `TRACEPARENT` never establishes agent identity on its own. See [`docs/detection.md#trace-context`](docs/detection.md#trace-context).

## Supported agents

Covers **79 canonical agent slugs** across major ecosystems — including Claude Code / Cowork, OpenAI Codex, Cursor / Cursor CLI, Gemini CLI, GitHub Copilot, Amp, Goose, OpenCode, Kiro, Pi, Cline, Roo Code, Warp, Devin, Aider, Windsurf, Zed, Kimi Code, Hermes Agent, OpenClaw, Grok Build, fx, and 50+ more.

Browse the auto-generated catalog in [`docs/agents.md`](docs/agents.md), or query it directly from the CLI with `is-ai-agent --list` / `is-ai-agent --list -o json`.

## Verified weekly against real agent CLIs

Detection rules drift as coding agents evolve. The [`tests/harnesses/`](tests/harnesses/README.md) lab runs unmodified agent CLIs inside Docker against a local scripted mock LLM gateway (no API keys or live inference) to capture each tool's exact shell-execution environment into [`tests/harnesses/inventory/observed.json`](tests/harnesses/inventory/observed.json). A weekly GitHub Actions workflow replays fresh releases against the detector and flags upstream environment changes automatically.

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
