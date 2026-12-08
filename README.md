# is-ai-agent

Detect whether a CLI is being invoked by an AI coding agent, and identify which one.

Follows the [`AI_AGENT` environment variable proposal](https://github.com/agentsmd/agents.md/issues/136) (originally `AGENT`, which it keeps as a legacy fallback). Lets your CLI adapt its output — structured errors, more verbose tracebacks, no interactive prompts — when it's running under an agent rather than a human.

Detection provides cooperative attribution from environment variables and a small filesystem check. Inherited markers do not prove that a model initiated this particular command, and no match does not prove a human caller. It identifies the harness, not the model selected inside it.

## Install

```toml
[dependencies]
is-ai-agent = "0.8"
```

## Command-line tool

The crate also ships an `is-ai-agent` binary. Prebuilt binaries for Linux
(musl, x86_64/aarch64), macOS (x86_64/aarch64) and Windows (x86_64/aarch64)
are attached to each [GitHub release](https://github.com/sdairs/is-ai-agent/releases).

```sh
mise use -g github:sdairs/is-ai-agent   # or: cargo binstall is-ai-agent / cargo install is-ai-agent
```

It is silent by default and answers through its exit status:

| Exit | Meaning                 |
| ---- | ----------------------- |
| `0`  | an AI agent was detected (or matched `--is` / `--known` filters) |
| `1`  | no matching AI agent was detected |
| `2`  | usage error             |

```sh
if is-ai-agent; then echo "i am AI"; fi
if is-ai-agent --is claude-code --is cowork; then echo "running under Claude"; fi
```

`-o, --output [<FORMAT>]` prints details to stdout without changing the exit status.
A bare `--output` defaults to `id`:

| Format | Agent detected                                         | No agent                |
| ------ | ------------------------------------------------------ | ----------------------- |
| `id` (default) | `claude-code`                                  | _(nothing)_             |
| `name` | `Claude Code`                                          | _(nothing)_             |
| `text` | `Claude Code (claude-code) detected via env CLAUDECODE=1` | `no AI agent detected` |
| `json` | full result (below)                                    | same keys, `null` values |
| `session-id` | opaque session/thread/run ID                     | _(nothing)_             |
| `trace-id` | W3C 32-hex trace ID                                | _(nothing)_             |
| `signal` | `env CLAUDECODE=1` / `file /opt/.devin`              | _(nothing)_             |

Additional flags:

- `--explain` — prints the primary agent, session/trace info, all matched signals (including nested agents), and ignored near-miss env vars (combine with `-o json` for structured output).
- `--all` — returns every detected agent in priority order (surfaces nested agents; JSON array with `-o json`).
- `--is <AGENT>` (repeatable) — exits `0` only if the detected agent matches one of the specified slugs/aliases.
- `--known` — excludes `AgentId::Unknown` fallbacks (`AGENT=1`, unrecognized `AI_AGENT`).
- `--list` — lists all supported canonical slugs (or full JSON catalog with `-o json`).
- `--from-env0` — reads NUL-delimited `KEY=VALUE\0` entries from stdin (native format of `env -0` and Linux `/proc/$PID/environ`).
- `--no-fs` — skips filesystem marker checks (`/opt/.devin`).
- `-q, --quiet` — suppresses stdout output.

```sh
agent=$(is-ai-agent --output) && echo "running under $agent"
is-ai-agent -o json | jq .
is-ai-agent --explain
is-ai-agent --from-env0 -o json < /proc/$$/environ
```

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

`signal` is `{"type":"file","path":"/opt/.devin"}` for filesystem signals.

## Usage

```rust
use is_ai_agent::{detect, is_ai_agent};

if is_ai_agent() {
    // emit structured/agent-friendly output
}

if let Some(agent) = detect() {
    eprintln!("running under {}", agent.name);
    // URL-safe slug, e.g. "claude-code"
    let slug = agent.id.as_str();
    // Opaque correlation id; its scope depends on the harness.
    if let Some(session) = &agent.session_id {
        eprintln!("session: {session}");
    }
    // Active W3C trace context, when present — forward it downstream.
    if let Some(trace_id) = agent.trace_id() {
        eprintln!("trace: {trace_id}");
    }
}
```

### Session id

`Agent::session_id` surfaces a harness-provided correlation identifier. A downstream tool can attach it to outbound requests (headers, query comments), but session, thread, task and run identifiers have different lifetimes.

The value is opaque: pair it with `agent.id`, and account for the scope below before correlating. `None` means no supported identifier was available for the detected identity. Identity and metadata are read on every detection call; there is no cross-call session cache.

| Agent | Source env var | Notes |
|---|---|---|
| Claude Code / Claude Cowork | `CLAUDE_CODE_SESSION_ID` | Tool/hook children track `/clear`; long-lived MCP servers can retain their startup ID. See lifecycle notes below. |
| CodeBuddy | `CODEBUDDY_SESSION_ID`, then `CLAUDE_SESSION_ID` | Dual-written to a `CLAUDE_*` mirror. |
| OpenAI Codex | `CODEX_THREAD_ID` | Thread correlation only. `CODEX_SESSION_ID` identifies the shared root session and is not returned in this field. |
| Amp | `AMP_CURRENT_THREAD_ID`, then `AGENT_THREAD_ID` | |
| Qwen Code | `QWEN_CODE_SESSION_ID` | |
| Cursor / Cursor CLI | `CURSOR_CONVERSATION_ID`, then `CURSOR_TRACE_ID` | Prefers conversation ID when present; trace ID scope is undocumented, so correlation may fragment. |
| GitHub Copilot | `COPILOT_AGENT_SESSION_ID`, then `COPILOT_AGENT_JOB_ID` | Job id is set by the Actions-based cloud coding agent. |
| Warp | `OZ_RUN_ID` | Run id; scope undocumented, so correlation may fragment. |
| Cline | `CLINE_TASK_ID` | |
| Roo Code | `ROO_CODE_TASK_ID` | |
| DeepSeek Harness | `DSH_SESSION_ID` | Nonblank, only after identity is established; the human web terminal also receives this variable. |
| Hermes Agent | `HERMES_SESSION_ID` | Nonblank session ID, not `HERMES_SESSION_THREAD_ID` messaging-thread routing metadata. |
| Grok Build | `GROK_SESSION_ID` | Nonblank; documented for tool commands and MCP servers since 1.0.4. |
| Pi | `PI_SESSION_ID` | Nonblank; injected into agent shell-tool commands, not human `!` / `!!` commands. |
| OpenCode | `OPENCODE_SESSION_ID` | Nonblank; injected by OpenCode v2 into shell-tool commands. |
| Goose | `AGENT_SESSION_ID` | Nonblank, only after Goose identity is established (`AGENT=goose` / `GOOSE_TERMINAL`); `goose term init` also exports it to human interactive shells, so it never establishes identity. |
| Crush | `CRUSH_SESSION_ID` | Nonblank; documented for hook subprocesses (not exported to the `bash` tool). |
| Antigravity | `ANTIGRAVITY_TRAJECTORY_ID` | Nonblank. |
| Kiro | `KIRO_SESSION_ID` | Nonblank. |
| Kimi Code | `KIMI_CODE_SESSION_ID` | Nonblank; injected into every Bash tool subprocess. |
| Letta Code | `LETTA_CONVERSATION_ID` | Nonblank; tracks the active conversation. |
| Qoder CLI | `QODER_SESSION_ID`, then `QODERCN_SESSION_ID` | Nonblank, only after Qoder identity is established (startup config inputs in plain CLI). |
| ZCode | `ZCODE_SESSION_ID` | Nonblank; injected by ZCode's bash tool alongside `CLAUDE_CODE_SESSION_ID`. |
| Oh My Pi | `PI_SESSION_ID` | Nonblank. |
| CodeWhale | `CODEWHALE_AGENT_THREAD_ID` | Nonblank; set in auto-review shell sessions. |
| Grok Bot | `CURSOR_CONVERSATION_ID` | Nonblank. |
| Muse | `JARVIS_SESSION_ID` | Nonblank, only after Muse identity is established (`JARVIS_SESSION_ID` alone never establishes identity). |
| Frontier Agent | `APODEX_SESSION_ID` | Nonblank; resumable run session ID. |
| fx | `FX_SESSION_ID` | Nonblank; top-level conversation session ID (stripped by `fx` when absent). |

New session sources reject whitespace-only values and preserve accepted values exactly. `DSH_PTY_SESSION_ID`, `KILO_RUN_ID`, `HERMES_SESSION_THREAD_ID` and trace context are not substitutes for these session IDs. Junie's observed `MATTERHORN_SESSION_ID` remains a research lead. There is no `GEMINI_CLI_SESSION_ID` rule.

With only `CODEX_SESSION_ID`, detection returns Codex with `session_id=None`; when `CODEX_THREAD_ID` is also present, the thread ID is returned. `CODEX_VERSION` and `CODEX_PERMISSION_PROFILE` are metadata, not identity rules or permission guarantees. See the [Codex subprocess contract](https://github.com/openai/codex/blob/ec4d27ae8088e67785fb6d913462c8433f99dd47/codex-rs/core/src/exec_env.rs#L13).

For Claude, Bash/PowerShell tools and hooks receive the current conversation ID, including after `/clear`. A stdio MCP server keeps its spawn-time value; implicit resume/continue can leave it with a startup ID. Bridge/cloud IDs use different namespaces and are not substituted. The child marker covers tools, hooks and statusline commands, not stdio MCP servers; the broader `CLAUDECODE` marker can also appear in IDE terminals. See [Claude's environment reference](https://code.claude.com/docs/en/env-vars).

Pi's CLI/RPC identity markers and shell-tool session injection have different scope: SDK embedding does not automatically set the former, and human shell commands do not receive the latter. See the [Pi environment contract](https://github.com/earendil-works/pi/blob/fde38ed7c2f64434beffc6c0ec3b9994cb89ae23/packages/coding-agent/docs/environment-variables.md).

### Trace context

When the agent runs under [OpenTelemetry tracing](https://www.w3.org/TR/trace-context/), it may publish a `TRACEPARENT` to its subprocesses. `Agent::traceparent` exposes the raw W3C value (forward it as a `traceparent` header to keep downstream requests on the same distributed trace), and `Agent::trace_id()` extracts just the 32-hex trace-id correlation key.

`TRACEPARENT` is read after an identity matches; it is not itself an identity or session signal. It may be inherited from the ambient environment. Claude Code and Qwen Code both support propagation:

- Claude requires telemetry and enhanced tracing (`CLAUDE_CODE_ENABLE_TELEMETRY=1` and `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1`). For a custom `ANTHROPIC_BASE_URL`, additionally set `CLAUDE_CODE_PROPAGATE_TRACEPARENT=1`; the direct Anthropic route does not require that extra flag. See [Claude tracing](https://code.claude.com/docs/en/monitoring-usage#traces-beta).
- Qwen Code gates propagation on telemetry and `outboundCorrelation.propagateTraceContext`. Its [shell context](https://github.com/QwenLM/qwen-code/blob/94104d5565b1d45de3d5e724215410fa26582ec7/packages/core/src/services/shellContextEnv.ts#L115) is prepared per session. A trace ID must not be treated as a conversation ID.

For tests or callers that want to consult a captured environment instead of the live process, use `Detector` (accepts `HashMap`, `BTreeMap`, slices of `(&str, &str)`, or closures) or `detect_with`:

```rust
use is_ai_agent::{AgentId, Detector, detect_all, explain, scrub_command};

let agent = Detector::from_env([("AI_AGENT", "goose")]).detect();
let report = Detector::process().no_filesystem().explain();
let all_agents = detect_all(); // surfaces nested agents in priority order

// Strip inherited agent markers from CLI integration test subprocesses
// without wiping PATH, HOME, or TMPDIR:
let mut cmd = std::process::Command::new("my-cli");
scrub_command(&mut cmd);
```

`AgentId` implements `Display`, `AsRef<str>`, `FromStr`, `Ord`, and `Hash`, with `AgentId::all()`, `AgentId::name()`, `AgentId::aliases()`, `AgentId::is_known()`, and `AgentId::from_generic_env()`. The core detection engine also supports `#![no_std]` + `alloc` via `default-features = false`.

## Detection order

1. The standard `AI_AGENT` (the [agents.md proposal](https://github.com/agentsmd/agents.md/issues/136), also read first by [@vercel/detect-agent](https://www.npmjs.com/package/@vercel/detect-agent)) and then the legacy `AGENT` env var, when their value names a known agent. If both name known agents, `AI_AGENT` wins. Existing canonical slugs are `goose`, `amp`, `claude-code`, `cowork`, `cursor`, `cursor-cli`, `gemini-cli`, `codex`, `augment`, `cline`, `opencode`, `trae`, `devin`, `replit`, `antigravity`, `github-copilot`, `crush`, `qwen-code`, `iflow-cli`, `amazon-q-cli`, `roo-code`, `codebuddy`, `grok-cli`, `warp`, `pi`, `kiro`, `firebender`, `openhands`, `vecli`, and `v0`; the seven new slugs and aliases are below. Generic aliases are explicit caller assertions, not claims that vendors export every spelling. A known outer identity wins over an inner harness marker. Whole-name matching comes before `@version` and `_<digit>...` version suffix handling, so `github_copilot_vscode_agent`, `github_copilot_app_agent`, `github_copilot_cloud_agent`, `goose@1.2.3`, `claude-code_2-1-201_agent`, and `devin_3000-11-1_agent` classify correctly without mangling non-version underscore values like `AGENT=pi_worker_1`.

   Blank/whitespace-only values and trimmed `0`, `false`, `no`, or `off` (case-insensitive) are ignored. They do not disable other detection: `AGENT=false` with `KILO=1` still identifies Kilo Code.
2. Tool-specific env vars:

   New rules use the exact predicates below. **Exact** means case-sensitive, without trimming; **nonblank** rejects whitespace-only values and preserves the original matched value.

   | Variant / display name | Canonical slug; extra generic aliases | Automatic detection | Evidence / scope |
   |---|---|---|---|
   | `DeepSeekHarness` / DeepSeek Harness | `deepseek-harness`; `dsh` | Exact `DSH_SHELL=1` | [Shell registry](https://github.com/deepseek-ai/deepseek-harness/blob/00102833dfaee1da9f48a3a8eae9d34005a75218/packages/shell/shell-env/src/index.ts#L156), [agent PTY](https://github.com/deepseek-ai/deepseek-harness/blob/00102833dfaee1da9f48a3a8eae9d34005a75218/packages/terminal/terminal-bash/src/index.ts#L64); inspected model tools and persistent terminal backend. |
   | `Hermes` / Hermes Agent | `hermes-agent`; `hermes` | Exact `HERMES_AGENT=true`, then nonblank `HERMES_SESSION_ID` fallback | [Subprocess contract](https://github.com/NousResearch/hermes-agent/blob/07646a7f72773e08197ac138295fba8f317973d2/website/docs/reference/environment-variables.md#L899). |
   | `OpenClaw` / OpenClaw | `openclaw` | Exact `OPENCLAW_SHELL=exec` | [Exec contract](https://github.com/openclaw/openclaw/blob/bab3136d3c6074faf0c91c409619969749885b7e/docs/tools/exec.md#L82); `tui-local`, `acp-client`, `acp` and other values do not match. |
   | `GrokBuild` / Grok Build | `grok-build` | Nonblank `GROK_SESSION_ID` | [1.0.4 changelog](https://x.ai/build/changelog), tool commands and MCP servers. Separate from legacy Grok CLI and Grok Bot. |
   | `KiloCode` / Kilo Code | `kilo-code`; `kilo`, `kilocode` | Exact `KILO=1`, before OpenCode | [CLI setup](https://github.com/Kilo-Org/kilocode/blob/640786b363b6f8b27d4e2ef5ad29dd014dae7c3c/packages/opencode/src/kilocode/cli/setup.ts#L82); inspected CLI, not every IDE surface. |
   | `Junie` / Junie | `junie` | Nonblank `JUNIE_SHIM_PATH` | [Official launcher](https://github.com/JetBrains/junie/blob/a3765b65ff98812ed33244bd242193146d2ea847/templates/junie.shim.sh#L696); shim-launched ancestry, without a human-command distinction. No `JUNIE_DATA` fallback. |
   | `VTCode` / VTCode | `vtcode` | Exact `VTCODE=1` | [Bootstrap](https://github.com/vinhnx/VTCode/blob/edad07882a01de96f116e949bd1cf611e020d449/src/main.rs#L149). |
   | `KimiCode` / Kimi Code | `kimi-code`; `kimi`, `kimi-cli` | Nonblank `KIMI_CODE_SESSION_ID` | [MoonshotAI/kimi-code#5053](https://github.com/MoonshotAI/kimi-code/pull/5053) (`bashTool.ts`); also populates `session_id`. |
   | `MistralVibe` / Mistral Vibe | `mistral-vibe`; `vibe` | Exact `VIBE_SESSION=1` | [v3.1.1](https://github.com/mistralai/mistral-vibe/releases/tag/v3.1.1) (`vibe/core/utils/shell.py`). |
   | `LettaCode` / Letta Code | `letta-code`; `letta` | Nonblank `LETTA_AGENT_ID`, `LETTA_CONVERSATION_ID` | `letta-ai/letta-code` (`src/tools/impl/shell-env.ts`). |
   | `Autohand` / Autohand Code | `autohand`; `autohand-code` | Exact `AUTOHAND_CLI=1` | `autohandai/code-cli` (`src/actions/command.ts`); launcher-level scope. |
   | `Fx` / fx | `fx`; `vercel-fx` | `AI_AGENT=fx`, nonblank `FX_SESSION_ID`, `FX_AGENT`, `FX_PARENT_SESSION_ID`, `FX_BIN` | `vercel-labs/fx` (`src/core/child_env/child_env.zig`); excludes config vars (`FX_HOME`, `FX_MODEL`, `FX_THEME`, etc.). |
   | `MimoCode` / MiMo Code | `mimo-code`; `mimocode`, `mimo` | Exact `MIMOCODE=1`, nonblank `MIMOCODE_PID`, before OpenCode | `XiaomiMiMo/MiMo-Code` (`packages/cli/src/index.ts`). |
   | `QoderCli` / Qoder CLI | `qoder-cli`; `qoder`, `qodercli`, `qoder-cn-cli`, `qoder_cn_cli` | Nonblank `QODER_CLI`, `QODERCN_CLI`, `QODER_AGENT`, `QODER_PROJECT_DIR`, `QODER_PLUGIN_ROOT`, `QODER_PLUGIN_DATA`, before Claude Code | Qoder docs & `aliyun/aliyun-cli` (`util/agent.go`); Qoder also injects `CLAUDECODE=1`. |
   | `MiniMaxCode` / MiniMax Code | `minimax-code`; `minimax`, `mcode`, `mavis` | Nonblank `MAVIS_SESSION_TRANSFER_CLIENT`, before Pi and OpenCode | Desktop runtime marker verified in `aliyun/aliyun-cli`. |
   | `MuseCode` / Muse Code | `muse-code`; `musecode` | Nonblank `MUSE_RELEASE_INFO` | Meta coding CLI (`expo/agent-cli-detector`, `ai-shifu/detect-agent`); distinct from personal agent `Muse`. |
   | `ZCode` / ZCode | `zcode`; `z-code` | Nonblank `ZCODE_SESSION_ID`, `ZCODE_PROJECT_DIR`, `ZCODE_RUNTIME_ENV`, `ZCODE_APP_VERSION`, before Claude Code | `zai-org/ZCode` (`04-bash.md`, `env.ts`); bash tool dual-writes `CLAUDE_CODE_SESSION_ID`. |
   | `Droid` / Factory Droid | `droid`; `factory-droid`, `factory` | Nonblank `DROID_CLI`, `FACTORY_PROJECT_DIR`, `DROID_PROJECT_DIR`, `DROID_PLUGIN_ROOT`, `DROID_PLUGIN_DATA`, before Claude Code | Factory hooks docs & .NET SDK (`DROID_CLI`). |
   | `OhMyPi` / Oh My Pi | `oh-my-pi`; `omp` | Nonblank `OMP_BASH_SESSION`, `PI_TOOL_CALL_ID`, before Pi | `can1357/oh-my-pi` (`session-processes.ts`, `tools/bash.ts`); also sets `PI_SESSION_ID`. |
   | `Aider` / Aider | `aider` | Exact `OR_APP_NAME=Aider` | `Aider-AI/aider` (`aider/llm.py`). |
   | `Zed` / Zed | `zed`; `zed-agent` | `TERM_PROGRAM=zed` or `ZED_TERM=true`, *and* `PAGER=""`, *and* `GIT_PAGER=cat` (checked after `TOOL_VARS`) | `zed-industries/zed` (`crates/acp_thread/src/terminal.rs`); bare `ZED_TERM` is ambient in human terminals. |
   | `CodeWhale` / CodeWhale | `codewhale` | Nonblank `CODEWHALE_AGENT_PROJECT`, `CODEWHALE_AGENT_POSTURE`, `CODEWHALE_AGENT_THREAD_ID`, `CODEWHALE_AGENT_TOOL_CALL_ID` | `codewhale-hq/Codewhale` (`crates/engine/src/tools/shell.rs`). |
   | `SandBaseHarness` / SandBase Harness | `sandbase-harness`; `sandbase` | Standard `AI_AGENT=sandbase-harness` | `sandbaseai/sandbase-harness` (`src/sandbox/agent-identity.ts`). |
   | `GrokBot` / Grok Bot | `grok-bot`; `grokbot` | Nonblank `SAND_AGENT`, `SAND_BOX_BOOT_ID`, `SAND_BOX_STORE_ID`, or `CURSOR_AGENT` + `SAND_MANIFEST_V2` + `SAND_SUPERVISOR_ENABLED` (before all Cursor rules) | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `expo/agent-cli-detector`. |
   | `QwenWork` / QwenWork | `qwenwork`; `qwen-work` | Nonblank `QODER_WORK_INTEGRATION_PRODUCT`, `QODERWORK_EXECUTION_ENV`, before Qoder CLI and Qwen Code | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `aliyun/aliyun-cli`. |
   | `WorkBuddy` / WorkBuddy | `workbuddy`; `work-buddy` | Nonblank `WORKBUDDY_APPLICATION_NAME`, `WORKBUDDY_APP_NAME`, before CodeBuddy and Claude Code | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `aliyun/aliyun-cli`. |
   | `Muse` / Muse | `muse`; `muse-agent` | Nonblank `JARVIS_IS_ASSIGNED`, `JARVIS_TOOL_CALL_ID`, `JARVIS_HATCHLING_ID`, `HATCH_API_SOCKET` | Meta personal agent (codename Hatch); HF, `ai-shifu/detect-agent`, `expo/agent-cli-detector`. |
   | `Cue` / Cue | `cue` | Nonblank `MANUS_LONG_DESKTOP_WORKER`, `MANUS_OPERATOR_PLATFORM`, before Manus | Manus desktop app; HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
   | `Manus` / Manus | `manus` | Nonblank `MANUS_ADDON_RUNTIME_SPEC_PATH`, `MANUS_ADDON_RUNTIME_SPECS_REVISION` | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
   | `DoubaoWork` / Doubao Work | `doubao-work`; `doubaowork` | Nonblank `DOUBAO_OFFICE_AGENT_NAME` | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
   | `FrontierAgent` / Frontier Agent | `frontier-agent`; `apodex` | Nonblank `APODEX_SESSION_ID` | `ApodexAI/FrontierAgent` (`apodex/run_layout.py`). |
   | `Instinct` / Instinct | `instinct` | Nonblank `INSTINCT_OUTER_TOOL_USE_ID`, `INSTINCT_OUTER_TOOL_USE_STARTED_AT`, `INSTINCT_OUTER_TOOL_USE_TIMEOUT_SECONDS` (outer sandbox, after CLIs) | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
   | `Today` / Today | `today` | Nonblank `TODAY_ENV` (outer sandbox, after CLIs) | `ai-shifu/detect-agent`. |
   | `GeminiTasks` / Tasks in Gemini | `gemini-tasks`; `gemini-spark` | Nonblank `GEMINI_WORKSPACE_DIR` (outer sandbox, end of `TOOL_VARS`) | `ai-shifu/detect-agent`. |
   | `Jules` / Jules | `jules`; `google-jules` | `HOME=/home/jules` *and* `USER=swebot` (checked after `TOOL_VARS`) | `sunsided/detect-coding-agent`, `laravel/agent-detector`. |
   | `Windsurf` / Windsurf | `windsurf`; `cascade` | Nonblank `WINDSURF_CASCADE_TERMINAL` | `sunsided/detect-coding-agent`, `laravel/agent-detector`; excludes ambient `CODEIUM_EDITOR_APP_ROOT`. |
   | `AstrBot` / AstrBot | `astrbot` | Nonblank `ASTRBOT_CLI` | `dtcxzyw/agent-detector`. |

   Declaration-only `AI_AGENT` / `AGENT` slugs are also recognized for OSS CLI harnesses without dedicated subprocess env markers yet: `claw-code` (`claw`), `reasonix` (`deepseek-reasonix`), `deepagents` (`deep-agents`, `deep-agents-code`), `prime-agent`, `jcode`, `codebuff` (`freebuff`), `hi`, `nanobot`, `zeroclaw` (`zero-claw`), `nanoclaw` (`nano-claw`), `picoclaw` (`pico-claw`), and `ironclaw` (`iron-claw`).

   Existing identities gain exact `CLAUDE_CODE_CHILD_SESSION=1` before broader Claude markers, nonblank `CODEX_SESSION_ID` as a Codex fallback, and nonblank `PI_SESSION_ID` as a Pi fallback. Other retained rules are listed below. Unless a predicate is written explicitly, these legacy rules accept any nonempty value; this refresh does not certify or tighten every legacy rule.

   | Variable | Agent |
   |---|---|
   | `CLAUDECODE`, `CLAUDE_CODE_ENTRYPOINT`, `CLAUDE_CODE_SESSION_ID`, `CLAUDE_CODE_EXECPATH` | Claude Code |
   | `CLAUDE_CODE_IS_COWORK` (refines any Claude Code identification when nonempty) | Claude Cowork |
   | `CODEBUDDY`, `CODEBUDDY_SESSION_ID`, `CODEBUDDY_PROJECT_DIR` (checked before Claude Code — CodeBuddy mirrors some `CLAUDE_*` vars) | CodeBuddy |
   | `CURSOR_AGENT` (set by both the CLI and the IDE's agent terminals) | Cursor |
   | `CURSOR_TRACE_ID` *and* `PAGER=head -n 10000 \| cat` (older builds; the PAGER override distinguishes agent mode from a human in Cursor's terminal) | Cursor |
   | `CURSOR_SANDBOX`, `CURSOR_EXTENSION_HOST_ROLE=agent-exec` | Cursor CLI |
   | `GEMINI_CLI` | Gemini CLI |
   | `QWEN_CODE` | Qwen Code |
   | `VECLI_SANDBOX`, `VECLI_DIR` (checked before `GEMINI_CLI` — veCLI is a Gemini CLI fork) | veCLI |
   | `CODEX_THREAD_ID`, `CODEX_SANDBOX`, `CODEX_SANDBOX_NETWORK_DISABLED`, `CODEX_CI` | OpenAI Codex |
   | `ANTIGRAVITY_AGENT`, `ANTIGRAVITY_PROJECT_ID`, `ANTIGRAVITY_CLI_ALIAS` (nonblank) | Antigravity |
   | `AUGMENT_AGENT` | Augment |
   | `CLINE_ACTIVE`, `CLINE_TASK_ID` | Cline |
   | `ROO_CODE_TASK_ID`, `ROO_ACTIVE` (nonblank), `ROO_CLI_RUNTIME` (nonblank) | Roo Code |
   | `CRUSH` | Crush |
   | `IFLOW_CLI` | iFlow CLI |
   | `OZ_RUN_ID` | Warp |
   | `PI_CODING_AGENT` | Pi |
   | `KIRO_AGENT_PATH` | Kiro |
   | `AGENT_CONTEXT_OUT` *and* `AGENT_DISPLAY_OUT` (the Kiro CLI exports this FIFO pair only while its agent drives the command; either alone is too generic) | Kiro |
   | `FIREBENDER_TERMINAL` | Firebender |
   | `PS1` or `PROMPT_COMMAND` containing `###PS1JSON###` | OpenHands |
   | `OPENCODE`, `OPENCODE_SESSION_ID` (nonblank), `OPENCODE_PID`, `OPENCODE_BIN_PATH`, `OPENCODE_SERVER`, `OPENCODE_APP_INFO`, `OPENCODE_MODES`, `OPENCODE_CLIENT` | OpenCode |
   | `TRAE_AI_SHELL_ID` | TRAE AI |
   | `GOOSE_TERMINAL` | Goose |
   | `AMP_CURRENT_THREAD_ID` | Amp |
   | `COPILOT_AGENT_SESSION_ID`, `COPILOT_AGENT`, `COPILOT_CLI`, `COPILOT_AGENT_JOB_ID` | GitHub Copilot |
   | `AWS_EXECUTION_ENV` containing `AmazonQ-For-CLI` | Amazon Q Developer CLI |
   | `DEVIN_DIR`, `DEVIN_DISABLE_HISTEXPAND` (nonblank, outer sandbox after CLIs) | Devin |

   Ordering disambiguates compatibility shims, forks, and outer sandboxes: Grok Bot precedes Cursor; WorkBuddy precedes CodeBuddy; Amp, WorkBuddy, CodeBuddy, Qoder CLI, ZCode, and Factory Droid precede Claude; Cowork refinement is preserved; QwenWork precedes Qoder CLI and Qwen Code; Qwen Code and veCLI precede Gemini CLI; Oh My Pi and MiniMax Code precede Pi; Kilo, MiMo Code, and MiniMax Code precede OpenCode; Cue precedes Manus; and outer sandbox/VM/terminal fallbacks (Devin env markers, Instinct, Today, Tasks in Gemini, Jules, Zed) run after explicit CLI markers so nested CLIs keep their own identity. Known generic names still win over these markers; bare generic true values do not.

3. Filesystem signals:

   | Path | Agent |
   |---|---|
   | `/opt/.devin` | Devin |

4. An unknown nonblank `AI_AGENT` name, or a bare true (`1`, `true`, `yes`, `on`) `AI_AGENT` or `AGENT` value, as a last resort, resolving to `AgentId::Unknown`. An unknown `AGENT` name such as `AGENT=build-01` is ignored, because the name is generic enough to collide with unrelated tooling. Tool-specific and filesystem signals outrank it, so `AGENT=1`, `KILO=1`, and `OPENCODE=1` together identify Kilo Code.

The detected `Agent` carries the `Signal` that matched, so callers can see exactly *how* detection fired.

### Intentional exclusions

`COPILOT_GITHUB_TOKEN`, `COPILOT_MODEL`, `COPILOT_ALLOW_ALL`, bare `REPL_ID`, and bare `GROK_AGENT` no longer trigger detection. Credentials, configuration and a workspace ID are insufficient; matching a token also copied it into the public/debug result. [`GROK_AGENT` is a profile selector](https://docs.x.ai/build/settings/reference#environment-variables). `GrokCli` and Replit remain available through their existing generic aliases (`grok` / `grok-cli` and `replit`). No `REPLIT_MODE` replacement is added.

`DSH_SESSION_ID` alone is insufficient because the [human web terminal also receives it](https://github.com/deepseek-ai/deepseek-harness/blob/00102833dfaee1da9f48a3a8eae9d34005a75218/packages/api/terminal-controller/src/index.ts#L346). `DEEPSEEK_API_KEY`, `DSH_HOME`, `DSH_PROFILE`, and `DSH_PROFILE_DIR` are not identity rules. The inspected DeepSeek tools supply fresh tool-owned values; arbitrary plugin propagation is not assumed. Selecting a DeepSeek or Qwen model in another harness does not identify that harness as DeepSeek Harness or Qwen Code.

Qwen Live Harness delegates to other coding harnesses. Its settings and `QWEN_CODE_NO_RELAUNCH` do not establish Qwen Code execution or a separate Qwen Live identity; the underlying executor is identified when its own marker is present. No new model, version, root-session, confidence, or multi-match fields are added.

### Evidence and remaining gaps

The [captured inventory](tests/harnesses/inventory/observed.json) records exact environments from real command tools using a scripted provider. The [harness README](tests/harnesses/README.md) explains how to replay it against the detector; the [discovery report](tests/harnesses/discovery.md) explains pinned versions, controls and limits. Six new identities were observed there: DeepSeek Harness, Hermes Agent, OpenClaw, Kilo Code, Junie and VTCode. Grok Build is supported from vendor documentation, without a live probe in this inventory. Source inspection and those controlled runs do not establish every installed version, operating system, IDE, human-command, nested or resumed-session path.

Cline CLI's observed wrapper/connector variables also appear in a non-agent command control, so its CLI detection gap remains. Goose 1.52.0 (pinned in `harnesses.json`) exposes only generic `AGENT_SESSION_ID` plus inherited provider/model configuration; Goose 1.60.0+ restored `AGENT=goose` and `GOOSE_TERMINAL=1` for developer shell commands. Junie's shim path identifies launcher ancestry, and the attempted interactive human-command control was inconclusive. The retained legacy rules remain subject to separate evidence review, as recorded in [issue #5](https://github.com/sdairs/is-ai-agent/issues/5).

## License

Dual-licensed under MIT or Apache-2.0, at your option.
