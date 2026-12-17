# is-ai-agent

[![CI](https://github.com/sdairs/is-ai-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/sdairs/is-ai-agent/actions/workflows/ci.yml)
[![Harness Lab](https://github.com/sdairs/is-ai-agent/actions/workflows/harness-tests.yml/badge.svg)](https://github.com/sdairs/is-ai-agent/actions/workflows/harness-tests.yml)
[![crates.io](https://img.shields.io/crates/v/is-ai-agent.svg)](https://crates.io/crates/is-ai-agent)
[![docs.rs](https://docs.rs/is-ai-agent/badge.svg)](https://docs.rs/is-ai-agent)
[![License](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue.svg)](#license)
[![Dependencies](https://img.shields.io/badge/runtime%20deps-0-brightgreen.svg)](#languages--packages)

Detect whether a CLI, library, or script is being run by an AI coding agent — and identify which one, its session ID, and its active W3C trace context. Follows the [`AI_AGENT` environment variable proposal](https://github.com/agentsmd/agents.md/issues/136) (with legacy `AGENT` fallback).

- **Adapt CLI output automatically** — drop spinners, pagers, and interactive prompts; emit structured errors or JSON when an agent is driving.
- **Correlate sessions & traces** — attach agent ID, scoped session ID (`"<slug>:<session_id>"`), and W3C `traceparent` to outbound requests, logs, or telemetry.
- **7 languages + standalone CLI, zero runtime dependencies** — native libraries for **Rust, Go, JavaScript/TypeScript, Python, Java 17, C# (.NET), and C++17**, plus a standalone binary for shell scripts, git hooks, and CI.
- **Guaranteed cross-language parity** — every binding is generated from a single declarative specification ([`spec/rules.json`](spec/rules.json)) and verified against a shared conformance suite ([`spec/conformance.json`](spec/conformance.json)) and real captured agent environments.

**7 languages + CLI** · **81 supported agents** · **32 session ID sources** · **W3C `traceparent` support** · **Zero runtime dependencies** · **Verified weekly against real CLIs in Docker**

## Languages & Packages

| Language | Package / Install | Runtime Deps | Docs |
| --- | --- | --- | --- |
| **Rust** (MSRV 1.85, `#![no_std]`) | `cargo add is-ai-agent` | `0` (optional `serde`) | [docs.rs](https://docs.rs/is-ai-agent) · [Quickstart](#rust) |
| **Go** (1.21+) | `go get github.com/sdairs/is-ai-agent` | `0` | [pkg.go.dev](https://pkg.go.dev/github.com/sdairs/is-ai-agent) · [Quickstart](#go) |
| **JavaScript / TypeScript** (Node 18+, ESM+CJS) | `npm install @sdairs/is-ai-agent` | `0` | [`js/README.md`](js/README.md) · [Quickstart](#javascript--typescript) |
| **Python** (3.9+, PEP 561 typed) | `pip install is-ai-agent` | `0` | [`python/README.md`](python/README.md) · [Quickstart](#python) |
| **Java** (17+) | `io.github.sdairs:is-ai-agent:0.10.0` | `0` | [`java/README.md`](java/README.md) · [Quickstart](#java-17) |
| **C# / .NET** (`netstandard2.1`, `net8.0`, NativeAOT) | `dotnet add package IsAiAgent` | `0` | [`csharp/README.md`](csharp/README.md) · [Quickstart](#c--net) |
| **C++17** (header-only / single-header) | CMake `FetchContent` or `is_ai_agent.hpp` | `0` | [`cpp/README.md`](cpp/README.md) · [Quickstart](#c17) |
| **CLI** (Linux, macOS, Windows) | `curl …/install.sh \| sh` / `mise` / `cargo` | static binary | [Command-line tool](#command-line-tool) |

## Quickstart

### Rust

```sh
cargo add is-ai-agent
```

Or add to `Cargo.toml` (optional `serde` feature adds `Serialize`/`Deserialize` while keeping zero default dependencies; disable default features for `#![no_std]` + `alloc`, `#![forbid(unsafe_code)]`):

```toml
[dependencies]
is-ai-agent = "0.10"
# is-ai-agent = { version = "0.10", features = ["serde"] }
# is-ai-agent = { version = "0.10", default-features = false }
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

### Go

```sh
go get github.com/sdairs/is-ai-agent
```

```go
package main

import (
	"fmt"

	isaiagent "github.com/sdairs/is-ai-agent"
)

func main() {
	if isaiagent.IsAIAgent() {
		// disable spinners, pagers, and interactive prompts
	}

	if agent, ok := isaiagent.Detect(); ok {
		fmt.Printf("running under %s (%s)\n", agent.Name, agent.ID)
		if session, ok := agent.ScopedSessionID(); ok {
			fmt.Printf("session: %s\n", session)
		}
		if traceID, ok := agent.TraceID(); ok {
			fmt.Printf("trace: %s\n", traceID)
		}
	}
}
```

### JavaScript / TypeScript

```sh
npm install @sdairs/is-ai-agent
```

```ts
import { detect, isAiAgent } from "@sdairs/is-ai-agent";

if (isAiAgent()) {
  // disable spinners, pagers, and interactive prompts
}

const agent = detect();
if (agent) {
  console.error(`running under ${agent.name} (${agent.id})`);
  if (agent.sessionId) {
    console.error(`session: ${agent.scopedSessionId()}`);
  }
  if (agent.traceId()) {
    console.error(`trace: ${agent.traceId()}`);
  }
}
```

Supports dual ESM (`import`) and CommonJS (`require("@sdairs/is-ai-agent")`), Node 18+, Bun, Deno, and Edge/browser runtimes (via `Detector.fromEnv(...)`). See [`js/README.md`](js/README.md).

### Python

```sh
pip install is-ai-agent
```

```python
import is_ai_agent

if is_ai_agent.is_ai_agent():
    # disable spinners, pagers, and interactive prompts
    ...

agent = is_ai_agent.detect()
if agent is not None:
    print(f"running under {agent.name} ({agent.id.slug})")
    if agent.session_id:
        print(f"session: {agent.scoped_session_id()}")
    if agent.trace_id():
        print(f"trace: {agent.trace_id()}")
```

Pure Python 3.9+ standard library with PEP 561 `py.typed` typing. See [`python/README.md`](python/README.md).

### Java 17

```xml
<dependency>
    <groupId>io.github.sdairs</groupId>
    <artifactId>is-ai-agent</artifactId>
    <version>0.10.0</version>
</dependency>
```

```java
import io.github.sdairs.isaiagent.IsAiAgent;

if (IsAiAgent.isAiAgent()) {
    // disable spinners, pagers, and interactive prompts
}

IsAiAgent.detect().ifPresent(agent -> {
    System.err.printf("running under %s (%s)%n", agent.name(), agent.id().slug());
    agent.scopedSessionId().ifPresent(s -> System.err.println("session: " + s));
    agent.traceId().ifPresent(t -> System.err.println("trace: " + t));
});
```

See [`java/README.md`](java/README.md) for Gradle, diagnostics (`explain()`), and `ProcessBuilder` scrubbing/impersonation.

### C# / .NET

```sh
dotnet add package IsAiAgent
```

```csharp
using System;
using IsAiAgent;

if (AgentDetector.IsAiAgent())
{
    // disable spinners, pagers, and interactive prompts
}

Agent? agent = AgentDetector.Detect();
if (agent is not null)
{
    Console.Error.WriteLine($"running under {agent.Name} ({agent.Id.ToSlug()})");
    if (agent.ScopedSessionId is not null)
        Console.Error.WriteLine($"session: {agent.ScopedSessionId}");
    if (agent.TraceId is not null)
        Console.Error.WriteLine($"trace: {agent.TraceId}");
}
```

Targets `netstandard2.1` and `net8.0` (NativeAOT-compatible). See [`csharp/README.md`](csharp/README.md).

### C++17

Use CMake `FetchContent` directly from this repository, or drop the amalgamated single header (`cpp/single_include/is_ai_agent.hpp`, also attached to every GitHub Release) into your project:

```cmake
include(FetchContent)
FetchContent_Declare(
    is_ai_agent
    GIT_REPOSITORY https://github.com/sdairs/is-ai-agent.git
    GIT_TAG        v0.10.0
)
FetchContent_MakeAvailable(is_ai_agent)
target_link_libraries(my_app PRIVATE is_ai_agent::is_ai_agent)
```

```cpp
#include <iostream>
#include "is_ai_agent/is_ai_agent.hpp" // or #include "is_ai_agent.hpp"

if (is_ai_agent::is_ai_agent()) {
    // disable spinners, pagers, and interactive prompts
}

if (const auto agent = is_ai_agent::detect()) {
    std::cerr << "running under " << agent->name
              << " (" << is_ai_agent::to_string(agent->id) << ")\n";
    if (const auto scoped = agent->scoped_session_id()) {
        std::cerr << "session: " << *scoped << "\n";
    }
    if (const auto trace_id = agent->trace_id()) {
        std::cerr << "trace: " << *trace_id << "\n";
    }
}
```

Define `IS_AI_AGENT_NO_FILESYSTEM` to omit `<filesystem>` entirely. See [`cpp/README.md`](cpp/README.md).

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

Prebuilt binaries for Linux (musl `x86_64`/`aarch64`), macOS (`x86_64`/`aarch64`), and Windows (`x86_64`/`aarch64`) — plus the C++17 single-header `is_ai_agent.hpp` — are attached to every [GitHub Release](https://github.com/sdairs/is-ai-agent/releases).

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
- `--list` — list all 81 canonical agent slugs (or full JSON catalog with `-o json`)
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

Running tests inside Claude Code, Cursor, or Codex leaks ambient agent variables into CLI integration test subprocesses, causing human-mode tests to silently execute in agent mode. Every language binding provides scrub and impersonate helpers (`scrub_command`/`impersonate_command` in Rust, `ScrubCommand`/`ImpersonateCommand` in Go, `scrubEnv`/`impersonateEnv` in JS/Python/C++, `IsAiAgent.scrub`/`impersonate` in Java, `AgentDetector.Scrub`/`Impersonate` in C#) that remove only detection and session variables without wiping `PATH`, `HOME`, or `TMPDIR`:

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

Every language binding exposes `detect_all` / `detectAll` / `DetectAll` for all distinct matched agents in priority order, and `explain` / `Explain` for the full diagnostic `DetectionReport`.

### Testing against captured environments

Every language binding supports constructing a pure `Detector` from an in-memory map (with filesystem checks disabled by default) or disabling filesystem checks on live inspection:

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

`session_id` extracts an opaque harness-provided correlation ID across **32 supported harnesses** (such as `CLAUDE_CODE_SESSION_ID`, `CODEX_THREAD_ID`, `CURSOR_CONVERSATION_ID`, `AMP_CURRENT_THREAD_ID`, and `OPENCODE_SESSION_ID`). Use `scoped_session_id` (`"<slug>:<session_id>"`) to avoid cross-harness collisions. Values are read fresh on every call with no caching; lifetimes (conversation, thread, task, or run) vary by harness. See [`docs/detection.md#session-id`](docs/detection.md#session-id) for the full table and lifecycle notes.

### Trace context

When a harness propagates OpenTelemetry [W3C Trace Context](https://www.w3.org/TR/trace-context/) via `TRACEPARENT` (e.g., Claude Code and Qwen Code), `traceparent` exposes the raw header for downstream forwarding, while `trace_id`, `parent_id`, and `trace_sampled` parse the validated fields. `TRACEPARENT` never establishes agent identity on its own. See [`docs/detection.md#trace-context`](docs/detection.md#trace-context).

## Supported agents

Covers **81 canonical agent slugs** across major ecosystems — including Claude Code / Cowork, OpenAI Codex, Cursor / Cursor CLI, Gemini CLI, GitHub Copilot, Amp, Goose, OpenCode, Kiro, Pi, Cline, Roo Code, Warp, Devin, Aider, Windsurf, Zed, Kimi Code, Hermes Agent, OpenClaw, Grok Build, fx, Freehand, Deep Agents, and 55+ more.

Browse the auto-generated catalog in [`docs/agents.md`](docs/agents.md), or query it directly from the CLI with `is-ai-agent --list` / `is-ai-agent --list -o json`.

## Single source of truth & conformance

All 7 language implementations are driven from [`spec/rules.json`](spec/rules.json) via `python3 scripts/generate.py` and checked in CI by `python3 scripts/conformance.py`, which asserts 100% identical outputs across Rust, Go, JS/TS, Python, Java, C#, and C++ on both [`spec/conformance.json`](spec/conformance.json) and the real captured harness environments in [`tests/harnesses/inventory/observed.json`](tests/harnesses/inventory/observed.json).

Maintainers cutting releases across all ecosystems can follow [`docs/publishing.md`](docs/publishing.md).

## Verified weekly against real agent CLIs

Detection rules drift as coding agents evolve. The [`tests/harnesses/`](tests/harnesses/README.md) lab runs unmodified agent CLIs inside Docker against a local scripted mock LLM gateway (no API keys or live inference) to capture each tool's exact shell-execution environment into [`tests/harnesses/inventory/observed.json`](tests/harnesses/inventory/observed.json). A weekly GitHub Actions workflow replays fresh releases against the detector and flags upstream environment changes automatically.

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option.
