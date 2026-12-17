# Detection Reference

`is-ai-agent` identifies AI coding agents from cooperative environment variables and filesystem signals. Because environment markers can be inherited by child processes, a match does not prove that a model initiated a specific command, and the absence of a match does not prove a human caller.

For the auto-generated summary table of all supported canonical slugs, display names, generic aliases, and `session_id` support, see [docs/agents.md](agents.md) (or run `is-ai-agent --list` / `is-ai-agent --list -o json`).

## Detection order

Signals are evaluated in four stages. The first matching stage determines the primary `Agent` (returned by `detect()`), while `detect_all()` and `explain()` collect all distinct matches in priority order.

### 1. Explicit generic environment variables (`AI_AGENT`, then `AGENT`)

The standard `AI_AGENT` ([agents.md proposal](https://github.com/agentsmd/agents.md/issues/136), also checked first by [@vercel/detect-agent](https://www.npmjs.com/package/@vercel/detect-agent)) is checked before the legacy `AGENT` variable.

- When either variable names a known agent, it wins over tool-specific and filesystem markers. If both name known agents, `AI_AGENT` wins.
- Generic aliases are explicit caller assertions, not claims that every vendor exports every spelling. A known outer identity wins over an inner harness marker.
- Classification checks the value in three stages (case-insensitive, trimmed):
  1. Whole trimmed value (so vendor names containing underscores, such as `github_copilot_vscode_agent`, `github_copilot_app_agent`, and `github_copilot_cloud_agent`, match intact).
  2. Prefix before `@` (`name@version`, e.g. `goose@1.2.3`, `v0@1.2.3`, `github_copilot_vscode_agent@1.2.3`).
  3. Prefix before `_<digit>...` (`name_version_surface`, e.g. `claude-code_2.1.0_cli`, `claude-code_2-1-201_agent`, `devin_3000-11-1_agent`). Requiring a leading digit after `_` avoids mangling unrelated underscore values such as `AGENT=pi_worker_1` or `AI_AGENT=grok_build`.
- Blank or whitespace-only values and trimmed `0`, `false`, `no`, or `off` (case-insensitive) are ignored. They do not disable other detection rules: `AGENT=false` with `KILO=1` still identifies Kilo Code.
- **Claude Cowork refinement**: If detection resolves to `ClaudeCode` (through `AI_AGENT`, `AGENT`, or any Claude Code environment variable) and `CLAUDE_CODE_IS_COWORK` is nonempty, the identity is refined to `Cowork`.

### 2. Tool-specific environment variables

When no known generic identity matched in stage 1, `is-ai-agent` evaluates a unified, priority-ordered list of tool-specific predicates.

Predicate semantics:

- **nonempty**: variable is set and not `""`.
- **nonblank**: variable is set and contains at least one non-whitespace character; the original value is preserved.
- **exact**: variable equals the literal string (case-sensitive, untrimmed).
- **trimmed exact**: `value.trim()` equals the literal string (case-sensitive).
- **contains**: variable is nonempty and contains the literal substring.
- **compound (`and`)**: every listed predicate must match; the first predicate is reported as the primary `Signal`.

#### Automatic detection rules (in priority order)

| Agent (`id`) | Predicates | Notes / Evidence |
|---|---|---|
| Grok Bot (`grok-bot`) | Nonblank `SAND_AGENT`, `SAND_BOX_BOOT_ID`, `SAND_BOX_STORE_ID`; or nonblank `SAND_MANIFEST_V2` *and* `CURSOR_AGENT` *and* `SAND_SUPERVISOR_ENABLED` | Precedes all Cursor rules (Grok Bot sets `CURSOR_AGENT=1` in local and cloud shells). HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `expo/agent-cli-detector`. |
| Amp (`amp`) | Nonempty `AMP_CURRENT_THREAD_ID` | Precedes Claude Code (Amp sets `CLAUDECODE=1` for compatibility). |
| WorkBuddy (`workbuddy`) | Nonblank `WORKBUDDY_APPLICATION_NAME`, `WORKBUDDY_APP_NAME` | Precedes CodeBuddy and Claude Code (embeds CodeBuddy Lite, which mirrors `CLAUDE_*` vars). HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `aliyun/aliyun-cli`. |
| CodeBuddy (`codebuddy`) | Nonempty `CODEBUDDY`, `CODEBUDDY_SESSION_ID`, `CODEBUDDY_PROJECT_DIR` | Precedes Claude Code (Claude Code derivative that mirrors `CLAUDE_*` vars). |
| QwenWork (`qwenwork`) | Nonblank `QODER_WORK_INTEGRATION_PRODUCT`, `QODERWORK_EXECUTION_ENV` | Precedes Qoder CLI and Qwen Code (built on Qoder Agent SDK). HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `aliyun/aliyun-cli`. |
| Qoder CLI (`qoder-cli`) | Nonblank `QODER_CLI`, `QODERCN_CLI`, `QODER_AGENT`, `QODER_PROJECT_DIR`, `QODER_PLUGIN_ROOT`, `QODER_PLUGIN_DATA` | Precedes Claude Code (injects `CLAUDECODE=1`). Qoder docs & `aliyun/aliyun-cli` (`util/agent.go`). |
| ZCode (`zcode`) | Nonblank `ZCODE_SESSION_ID`, `ZCODE_PROJECT_DIR`, `ZCODE_RUNTIME_ENV`, `ZCODE_APP_VERSION` | Precedes Claude Code (bash tool dual-writes `CLAUDE_CODE_SESSION_ID`). `zai-org/ZCode` (`04-bash.md`, `env.ts`). |
| Factory Droid (`droid`) | Nonblank `DROID_CLI`, `FACTORY_SESSION_ID`, `DROID_PROTECTED_PID`, `FACTORY_PROJECT_DIR`, `DROID_PROJECT_DIR`, `DROID_PLUGIN_ROOT`, `DROID_PLUGIN_DATA` | Precedes Claude Code (mirrors `CLAUDE_*` hook vars). Verified live in `@factory/cli` 1.36.0 (`FACTORY_SESSION_ID`, `DROID_PROTECTED_PID`) + Factory hooks docs & .NET SDK (`DROID_CLI`). |
| Muse Code (`muse-code`) | Nonblank `MUSE_RELEASE_INFO` | Precedes Claude Code. Meta coding CLI (distinct from personal agent `Muse`). `expo/agent-cli-detector`, `ai-shifu/detect-agent`. |
| Grok Build (`grok-build`) | Exact `GROK_AGENT=1`; nonblank `GROK_SESSION_ID` | Precedes Claude Code (supports Claude Code plugin compat). `xai-org/grok-build` (`apply_grok_agent_marker` forces `GROK_AGENT=1` on agent terminals, distinct from non-`"1"` profile selectors) and [1.0.4 changelog](https://x.ai/build/changelog) (`GROK_SESSION_ID`). Verified live in `grok 1.0.112`. Distinct from Grok CLI and Grok Bot. |
| Oh My Pi (`oh-my-pi`) | Exact `OMPCODE=1`; nonblank `OMP_BASH_SESSION`, `PI_TOOL_CALL_ID` | Precedes both Claude Code and Pi (verified live in `omp/19.7.1`: injects `CLAUDECODE=1` and exports `PI_SESSION_ID`). `can1357/oh-my-pi` (`session-processes.ts`, `tools/bash.ts`). |
| Claude Cowork (`cowork`) | Nonempty `CLAUDE_CODE_IS_COWORK` | Also refines any `ClaudeCode` detection to `Cowork`. |
| Claude Code (`claude-code`) | Exact `CLAUDE_CODE_CHILD_SESSION=1`; nonempty `CLAUDECODE`, `CLAUDE_CODE_ENTRYPOINT`, `CLAUDE_CODE_SESSION_ID`, `CLAUDE_CODE_EXECPATH` | `CLAUDE_SESSION_ID` and `CLAUDE_PROJECT_DIR` alone do not match. |
| Cursor CLI (`cursor-cli`) | Trimmed exact `CURSOR_EXTENSION_HOST_ROLE=agent-exec`; nonempty `CURSOR_SANDBOX` | Precedes generic `CURSOR_AGENT`. |
| Cursor (`cursor`) | Nonempty `CURSOR_AGENT` | Set by both the CLI and IDE agent terminals. Legacy pre-v3.7 `CURSOR_TRACE_ID` + `PAGER` fallback appears below after explicit CLIs. |
| Qwen Code (`qwen-code`) | Nonempty `QWEN_CODE` | Precedes Gemini CLI (Gemini CLI fork inheriting `GEMINI_CLI=1`). |
| veCLI (`vecli`) | Nonempty `VECLI_SANDBOX`, `VECLI_DIR` | Precedes Gemini CLI (Gemini CLI fork inheriting `GEMINI_CLI=1`). |
| Gemini CLI (`gemini-cli`) | Nonempty `GEMINI_CLI` | |
| OpenAI Codex (`codex`) | Nonempty `CODEX_THREAD_ID`, `CODEX_SANDBOX`, `CODEX_SANDBOX_NETWORK_DISABLED`, `CODEX_CI`; nonblank `CODEX_SESSION_ID` | See [Codex subprocess contract](https://github.com/openai/codex/blob/ec4d27ae8088e67785fb6d913462c8433f99dd47/codex-rs/core/src/exec_env.rs#L13). |
| Antigravity (`antigravity`) | Nonempty `ANTIGRAVITY_AGENT`, `ANTIGRAVITY_PROJECT_ID`; nonblank `ANTIGRAVITY_CLI_ALIAS` | |
| Augment (`augment`) | Nonempty `AUGMENT_AGENT` | |
| Cline (`cline`) | Nonempty `CLINE_ACTIVE`, `CLINE_TASK_ID` | |
| Roo Code (`roo-code`) | Nonempty `ROO_CODE_TASK_ID`; nonblank `ROO_ACTIVE`, `ROO_CLI_RUNTIME` | Observed in third-party detectors and CLI runtimes. |
| Crush (`crush`) | Nonempty `CRUSH` | |
| iFlow CLI (`iflow-cli`) | Nonempty `IFLOW_CLI` | |
| Warp (`warp`) | Nonempty `OZ_RUN_ID` | Warp's agent mode (internally "Oz"). |
| MiniMax Code (`minimax-code`) | Nonblank `MAVIS_SESSION_TRANSFER_CLIENT`, `__MAVIS_MCODE_TOOLS_BROKER_ENDPOINT` | Precedes Pi and OpenCode (vendors `pi-mono` and previously embedded OpenCode). Verified in `aliyun/aliyun-cli` and live in `@minimax-ai/code` 0.8.8 (`__MAVIS_MCODE_TOOLS_BROKER_ENDPOINT`). |
| Pi (`pi`) | Nonempty `PI_CODING_AGENT`; nonblank `PI_SESSION_ID` | [Pi environment contract](https://github.com/earendil-works/pi/blob/fde38ed7c2f64434beffc6c0ec3b9994cb89ae23/packages/coding-agent/docs/environment-variables.md). |
| Kiro (`kiro`) | Nonempty `KIRO_AGENT_PATH`; nonblank `KIRO_SESSION_ID`; or nonempty `AGENT_CONTEXT_OUT` *and* `AGENT_DISPLAY_OUT` | Explicit `KIRO_AGENT_PATH` (legacy 1.x/2.x) and `KIRO_SESSION_ID` (verified in `kiro-cli 3.11.1` binary & embedded docs, where `KIRO_AGENT_PATH` is no longer present) precede the FIFO pair fallback; either FIFO variable alone is ignored. |
| Firebender (`firebender`) | Nonempty `FIREBENDER_TERMINAL` | |
| Amazon Q Developer CLI (`amazon-q-cli`) | `AWS_EXECUTION_ENV` contains `AmazonQ-For-CLI` | |
| OpenHands (`openhands`) | `PS1` or `PROMPT_COMMAND` contains `###PS1JSON###` | Wraps terminal prompts in JSON metadata markers. |
| Kilo Code (`kilo-code`) | Exact `KILO=1` | Precedes OpenCode (OpenCode fork). [CLI setup](https://github.com/Kilo-Org/kilocode/blob/640786b363b6f8b27d4e2ef5ad29dd014dae7c3c/packages/opencode/src/kilocode/cli/setup.ts#L82); CLI scope, not every IDE surface. |
| MiMo Code (`mimo-code`) | Exact `MIMOCODE=1`; nonblank `MIMOCODE_PID` | Precedes OpenCode (OpenCode fork). `XiaomiMiMo/MiMo-Code` (`packages/cli/src/index.ts`). |
| OpenCode (`opencode`) | Nonempty `OPENCODE`, `OPENCODE_PID`, `OPENCODE_BIN_PATH`, `OPENCODE_SERVER`, `OPENCODE_APP_INFO`, `OPENCODE_MODES`, `OPENCODE_CLIENT`; nonblank `OPENCODE_SESSION_ID` | Wide net because Bun-compiled builds may not forward runtime `process.env` mutations; `OPENCODE_CLIENT` is set in ACP/desktop embeddings. |
| TRAE AI (`trae`) | Nonempty `TRAE_AI_SHELL_ID` | |
| Goose (`goose`) | Nonempty `GOOSE_TERMINAL` | |
| GitHub Copilot (`github-copilot`) | Nonempty `COPILOT_AGENT_SESSION_ID`, `COPILOT_AGENT`, `COPILOT_CLI`, `COPILOT_AGENT_JOB_ID` | Covers VS Code agent terminals, Copilot CLI, and the Actions-based cloud coding agent. |
| DeepSeek Harness (`deepseek-harness`) | Exact `DSH_SHELL=1` | [Shell registry](https://github.com/deepseek-ai/deepseek-harness/blob/00102833dfaee1da9f48a3a8eae9d34005a75218/packages/shell/shell-env/src/index.ts#L156), [agent PTY](https://github.com/deepseek-ai/deepseek-harness/blob/00102833dfaee1da9f48a3a8eae9d34005a75218/packages/terminal/terminal-bash/src/index.ts#L64); model tools and persistent terminal backend. |
| Hermes Agent (`hermes-agent`) | Exact `HERMES_AGENT=true`; nonblank `HERMES_SESSION_ID` fallback | [Subprocess contract](https://github.com/NousResearch/hermes-agent/blob/07646a7f72773e08197ac138295fba8f317973d2/website/docs/reference/environment-variables.md#L899). |
| OpenClaw (`openclaw`) | Exact `OPENCLAW_SHELL=exec` | [Exec contract](https://github.com/openclaw/openclaw/blob/bab3136d3c6074faf0c91c409619969749885b7e/docs/tools/exec.md#L82); `tui-local`, `acp-client`, `acp`, and other values do not match. |
| Junie (`junie`) | Nonblank `JUNIE_SHIM_PATH` | [Official launcher](https://github.com/JetBrains/junie/blob/a3765b65ff98812ed33244bd242193146d2ea847/templates/junie.shim.sh#L696); shim-launched ancestry without a human-command distinction. No `JUNIE_DATA` fallback. |
| VTCode (`vtcode`) | Exact `VTCODE=1` | [Bootstrap](https://github.com/vinhnx/VTCode/blob/edad07882a01de96f116e949bd1cf611e020d449/src/main.rs#L149). |
| Kimi Code (`kimi-code`) | Nonblank `KIMI_CODE_SESSION_ID` | [MoonshotAI/kimi-code#5053](https://github.com/MoonshotAI/kimi-code/pull/5053) (`bashTool.ts`); also populates `session_id`. |
| Mistral Vibe (`mistral-vibe`) | Exact `VIBE_SESSION=1` | [v3.1.1](https://github.com/mistralai/mistral-vibe/releases/tag/v3.1.1) (`vibe/core/utils/shell.py`). |
| Letta Code (`letta-code`) | Nonblank `LETTA_AGENT_ID`, `LETTA_CONVERSATION_ID` | `letta-ai/letta-code` (`src/tools/impl/shell-env.ts`). |
| Autohand Code (`autohand`) | Exact `AUTOHAND_CLI=1` | `autohandai/code-cli` (`src/actions/command.ts`); launcher-level scope. |
| fx (`fx`) | Nonblank `FX_SESSION_ID`, `FX_AGENT`, `FX_PARENT_SESSION_ID`, `FX_BIN` | `vercel-labs/fx` (`src/core/child_env/child_env.zig`); also exports `AI_AGENT=fx`; excludes config vars (`FX_HOME`, `FX_MODEL`, `FX_THEME`, etc.). |
| Deep Agents (`deepagents`) | Exact `DEEPAGENTS_CODE=1` | LangChain Deep Agents Code (`dcode`), [langchain-ai/deepagents#7701](https://github.com/langchain-ai/deepagents/pull/7701) (`LocalShellBackend` since v0.2.8). Verified live in `deepagents-code 0.2.27`. |
| Freehand (`freehand`) | Nonblank `FREEHAND_SESSION` | Microsoft Freehand (`microsoft/FreeHand`, `src/freehand/runtime/agent.py` `tool_bash`). Verified live in `freehand-ai 0.1.5`; holds the session directory path rather than an opaque ID, so it is not mapped to `session_id`. |
| Aider (`aider`) | Exact `OR_APP_NAME=Aider` | `Aider-AI/aider` (`aider/llm.py`). |
| CodeWhale (`codewhale`) | Nonblank `CODEWHALE_AGENT_PROJECT`, `CODEWHALE_AGENT_POSTURE`, `CODEWHALE_AGENT_THREAD_ID`, `CODEWHALE_AGENT_TOOL_CALL_ID` | `codewhale-hq/Codewhale` (`crates/engine/src/tools/shell.rs`). |
| Frontier Agent (`frontier-agent`) | Nonblank `APODEX_SESSION_ID` | `ApodexAI/FrontierAgent` (`apodex/run_layout.py`). |
| Windsurf (`windsurf`) | Nonblank `WINDSURF_CASCADE_TERMINAL` | `sunsided/detect-coding-agent`, `laravel/agent-detector`; excludes ambient `CODEIUM_EDITOR_APP_ROOT`. |
| AstrBot (`astrbot`) | Nonblank `ASTRBOT_CLI` | `dtcxzyw/agent-detector`. |
| Muse (`muse`) | Nonblank `JARVIS_IS_ASSIGNED`, `JARVIS_TOOL_CALL_ID`, `JARVIS_HATCHLING_ID`, `HATCH_API_SOCKET` | Meta personal agent (codename Hatch; distinct from `MuseCode`). HF `/api/agent-harnesses`, `ai-shifu/detect-agent`, `expo/agent-cli-detector`. |
| Cue (`cue`) | Nonblank `MANUS_LONG_DESKTOP_WORKER`, `MANUS_OPERATOR_PLATFORM` | Precedes Manus (Manus desktop app). HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
| Manus (`manus`) | Nonblank `MANUS_ADDON_RUNTIME_SPEC_PATH`, `MANUS_ADDON_RUNTIME_SPECS_REVISION` | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
| Doubao Work (`doubao-work`) | Nonblank `DOUBAO_OFFICE_AGENT_NAME` | HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
| Cursor (`cursor`, legacy pre-v3.7 fallback) | Nonempty `CURSOR_TRACE_ID` *and* exact `PAGER=head -n 10000 \| cat` | Older Cursor builds set `CURSOR_TRACE_ID` in every integrated terminal; the `PAGER` override distinguishes agent mode from a human terminal. Checked after explicit modern CLIs. |
| Devin (`devin`, outer sandbox) | Nonblank `DEVIN_DIR`, `DEVIN_DISABLE_HISTEXPAND` | Outer sandbox fallback after CLIs (also checked via `/opt/.devin` in stage 3). Devin CLI [v3000.11.1+](https://docs.devin.ai/cli/changelog/stable) also exports `AI_AGENT=devin_<version>_agent` in agent shell commands (matched in stage 1 unless another agent already set `AI_AGENT`). |
| Instinct (`instinct`, outer sandbox) | Nonblank `INSTINCT_OUTER_TOOL_USE_ID`, `INSTINCT_OUTER_TOOL_USE_STARTED_AT`, `INSTINCT_OUTER_TOOL_USE_TIMEOUT_SECONDS` | Outer sandbox fallback after CLIs. HF `/api/agent-harnesses`, `ai-shifu/detect-agent`. |
| Today (`today`, outer sandbox) | Nonblank `TODAY_ENV` | Outer sandbox fallback after CLIs. `ai-shifu/detect-agent`. |
| Tasks in Gemini (`gemini-tasks`, outer sandbox) | Nonblank `GEMINI_WORKSPACE_DIR` | Outer sandbox fallback after CLIs. `ai-shifu/detect-agent`. |
| Jules (`jules`, outer VM) | Exact `USER=swebot` *and* exact `HOME=/home/jules` | Outer cloud VM fallback after CLIs. `sunsided/detect-coding-agent`, `laravel/agent-detector`. |
| Zed (`zed`, outer ACP terminal) | (Exact `TERM_PROGRAM=zed` or exact `ZED_TERM=true`) *and* exact `PAGER=""` *and* exact `GIT_PAGER=cat` | Checked after all CLIs because external ACP agents launched by Zed also receive these vars; bare `ZED_TERM` is ambient in human terminals. `zed-industries/zed` (`crates/acp_thread/src/terminal.rs`). |

#### Ordering and disambiguation rules

Rule precedence disambiguates compatibility shims, forks, and outer sandboxes:

- **Grok Bot** precedes all **Cursor** / **Cursor CLI** rules.
- **WorkBuddy** precedes **CodeBuddy**; **Amp**, **WorkBuddy**, **CodeBuddy**, **Qoder CLI**, **ZCode**, **Factory Droid**, **Muse Code**, **Grok Build**, and **Oh My Pi** precede **Claude Code**.
- **QwenWork** precedes **Qoder CLI** and **Qwen Code**.
- **Cursor CLI** markers precede generic `CURSOR_AGENT`; the legacy pre-v3.7 `CURSOR_TRACE_ID` + `PAGER` fallback runs after explicit modern CLI markers.
- **Qwen Code** and **veCLI** precede **Gemini CLI**.
- **Oh My Pi** and **MiniMax Code** precede **Pi**.
- **MiniMax Code**, **Kilo Code**, and **MiMo Code** precede **OpenCode**.
- Explicit `KIRO_AGENT_PATH` and `KIRO_SESSION_ID` precede Kiro's un-namespaced `AGENT_CONTEXT_OUT` + `AGENT_DISPLAY_OUT` FIFO fallback.
- **Cue** precedes **Manus**.
- Outer sandbox, VM, and terminal fallbacks (**Devin** env markers, **Instinct**, **Today**, **Tasks in Gemini**, **Jules**, and **Zed**) run at the end of stage 2 so nested CLIs invoked inside them keep their own identity.
- Known generic names in `AI_AGENT` / `AGENT` win over all tool-specific markers; bare truthy generic values do not.

#### Generic-only and declaration-only slugs

Some agents have no dedicated tool-specific environment markers and are identified through `AI_AGENT` / `AGENT`:

- **Standard `AI_AGENT` emitters**: `v0` (`v0`, `v0@<version>`) and `sandbase-harness` (`sandbase`; `sandbaseai/sandbase-harness`, `src/sandbox/agent-identity.ts`).
- **Identities without safe tool-specific markers**: `replit` and `grok-cli` (`grok`); see [Intentional exclusions](#intentional-exclusions).
- **Declaration-only OSS CLI harnesses**: `claw-code` (`claw`), `reasonix` (`deepseek-reasonix`), `prime-agent`, `jcode`, `codebuff` (`freebuff`), `hi`, `nanobot`, `zeroclaw` (`zero-claw`), `nanoclaw` (`nano-claw`), `picoclaw` (`pico-claw`), `ironclaw` (`iron-claw`), and `pax` (`pydantic-ai-pax`).

### 3. Filesystem signals

When no stage 1 or stage 2 signal matches (and filesystem checks are enabled), `is-ai-agent` checks marker files:

| Path | Agent |
|---|---|
| `/opt/.devin` | Devin (`devin`) |

Pass `--no-fs` on the CLI or call `Detector::no_filesystem()` in Rust to skip filesystem checks.

### 4. Generic fallback

As a last resort, an unknown nonblank `AI_AGENT` name or a bare truthy (`1`, `true`, `yes`, `on`, case-insensitive) `AI_AGENT` or `AGENT` value resolves to `AgentId::Unknown`.

An unrecognized `AGENT` name such as `AGENT=build-01` is ignored because the variable name is generic enough to collide with unrelated CI or build tooling. Tool-specific and filesystem signals always outrank generic fallbacks, so `AGENT=1`, `KILO=1`, and `OPENCODE=1` together identify Kilo Code.

Every detected `Agent` carries the `Signal` that matched, so callers can inspect exactly how detection fired.

## Session ID

`Agent::session_id` surfaces a harness-provided correlation identifier. Downstream tools can attach it to outbound requests (headers, query comments), keeping in mind that session, thread, task, and run identifiers have different lifetimes.

The value is opaque: pair it with `agent.id` (or call `agent.scoped_session_id()`, which formats `"<slug>:<session_id>"`), and account for the scope below before correlating. `None` means no supported identifier was available for the detected identity. Identity and metadata are read fresh on every detection call with no cross-call cache.

| Agent | Source env var(s) (in priority order) | Notes |
|---|---|---|
| Claude Code / Claude Cowork | `CLAUDE_CODE_SESSION_ID` (nonempty) | Tool/hook children track `/clear`; long-lived MCP servers can retain their startup ID. See lifecycle notes below. |
| CodeBuddy | `CODEBUDDY_SESSION_ID`, then `CLAUDE_SESSION_ID` (nonempty) | Dual-written to a `CLAUDE_*` mirror. |
| OpenAI Codex | `CODEX_THREAD_ID` (nonempty) | Thread correlation only. `CODEX_SESSION_ID` identifies the shared root session and is not returned in this field. |
| Amp | `AMP_CURRENT_THREAD_ID`, then `AGENT_THREAD_ID` (nonempty) | |
| Qwen Code | `QWEN_CODE_SESSION_ID` (nonempty) | |
| Cursor / Cursor CLI | `CURSOR_CONVERSATION_ID` (nonblank), then `CURSOR_TRACE_ID` (nonempty) | Prefers conversation ID when present; trace ID scope is undocumented, so correlation may fragment. |
| GitHub Copilot | `COPILOT_AGENT_SESSION_ID`, then `COPILOT_AGENT_JOB_ID` (nonempty) | Job ID is set by the Actions-based cloud coding agent. |
| Warp | `OZ_RUN_ID` (nonempty) | Run ID; scope undocumented, so correlation may fragment. |
| Cline | `CLINE_TASK_ID` (nonempty) | |
| Roo Code | `ROO_CODE_TASK_ID` (nonempty) | |
| DeepSeek Harness | `DSH_SESSION_ID` (nonblank) | Read only after identity is established; the human web terminal also receives this variable. |
| Hermes Agent | `HERMES_SESSION_ID` (nonblank) | Session ID, not `HERMES_SESSION_THREAD_ID` messaging-thread routing metadata. |
| Grok Build | `GROK_SESSION_ID` (nonblank) | Documented for tool commands and MCP servers since 1.0.4. |
| Pi | `PI_SESSION_ID` (nonblank) | Injected into agent shell-tool commands, not human `!` / `!!` commands. |
| OpenCode | `OPENCODE_SESSION_ID` (nonblank) | Injected by OpenCode v2 into shell-tool commands. |
| Goose | `AGENT_SESSION_ID` (nonblank) | Read only after Goose identity is established (`AGENT=goose` / `GOOSE_TERMINAL`); `goose term init` also exports it to human interactive shells, so it never establishes identity. |
| Crush | `CRUSH_SESSION_ID` (nonblank) | Documented for hook subprocesses (not exported to the `bash` tool). |
| Antigravity | `ANTIGRAVITY_TRAJECTORY_ID` (nonblank) | |
| Kiro | `KIRO_SESSION_ID` (nonblank) | |
| Kimi Code | `KIMI_CODE_SESSION_ID` (nonblank) | Injected into every Bash tool subprocess. |
| Letta Code | `LETTA_CONVERSATION_ID` (nonblank) | Tracks the active conversation. |
| Qoder CLI | `QODER_SESSION_ID`, then `QODERCN_SESSION_ID` (nonblank) | Read only after Qoder identity is established (startup config inputs in plain CLI). |
| ZCode | `ZCODE_SESSION_ID` (nonblank) | Injected by ZCode's bash tool alongside `CLAUDE_CODE_SESSION_ID`. |
| Oh My Pi | `PI_SESSION_ID` (nonblank) | |
| CodeWhale | `CODEWHALE_AGENT_THREAD_ID` (nonblank) | Set in auto-review shell sessions. |
| Grok Bot | `CURSOR_CONVERSATION_ID` (nonblank) | |
| Muse | `JARVIS_SESSION_ID` (nonblank) | Read only after Muse identity is established (`JARVIS_SESSION_ID` alone never establishes identity). |
| Frontier Agent | `APODEX_SESSION_ID` (nonblank) | Resumable run session ID. |
| fx | `FX_SESSION_ID` (nonblank) | Top-level conversation session ID (stripped by `fx` when absent). |
| Factory Droid | `FACTORY_SESSION_ID` (nonblank) | Injected into headless `Execute` tool subprocesses (verified live in `@factory/cli` 1.36.0). |

`DSH_PTY_SESSION_ID`, `KILO_RUN_ID`, `HERMES_SESSION_THREAD_ID`, and W3C trace context are not used as session IDs. Junie's observed `MATTERHORN_SESSION_ID` is not mapped, and there is no `GEMINI_CLI_SESSION_ID` rule.

### Lifecycle notes

- **OpenAI Codex**: With only `CODEX_SESSION_ID`, detection returns Codex with `session_id = None`; when `CODEX_THREAD_ID` is also present, the thread ID is returned. `CODEX_VERSION` and `CODEX_PERMISSION_PROFILE` are metadata, not identity rules or permission guarantees. See the [Codex subprocess contract](https://github.com/openai/codex/blob/ec4d27ae8088e67785fb6d913462c8433f99dd47/codex-rs/core/src/exec_env.rs#L13).
- **Claude Code / Claude Cowork**: Bash/PowerShell tools and hooks receive the current conversation ID, including after `/clear`. A stdio MCP server keeps its spawn-time value; implicit resume/continue can leave it with a startup ID. Bridge/cloud IDs use different namespaces and are not substituted. `CLAUDE_CODE_CHILD_SESSION=1` covers tools, hooks, and statusline commands (not stdio MCP servers), whereas the broader `CLAUDECODE` marker can also appear in IDE terminals. See [Claude's environment reference](https://code.claude.com/docs/en/env-vars).
- **Pi**: CLI/RPC identity markers (`PI_CODING_AGENT`) and shell-tool session injection (`PI_SESSION_ID`) have different scope: SDK embedding does not automatically set the former, and human `!` / `!!` shell commands do not receive the latter. See the [Pi environment contract](https://github.com/earendil-works/pi/blob/fde38ed7c2f64434beffc6c0ec3b9994cb89ae23/packages/coding-agent/docs/environment-variables.md).

## Trace context

When an agent runs under [W3C Trace Context / OpenTelemetry tracing](https://www.w3.org/TR/trace-context/), it may publish a `TRACEPARENT` environment variable to its subprocesses. `Agent::traceparent` exposes the raw nonblank value for forwarding downstream as a `traceparent` header, while `Agent::trace_id()`, `Agent::parent_id()`, and `Agent::trace_sampled()` parse validated W3C fields (requiring lowercase hex, non-zero trace/parent IDs, version `!= "ff"`, and exact 4-field length for version `"00"`).

`TRACEPARENT` is read only after an agent identity matches; it is neither an identity signal nor a session ID, and it may be inherited from the ambient environment.

Known propagation controls:

- **Claude Code**: Requires telemetry and enhanced tracing (`CLAUDE_CODE_ENABLE_TELEMETRY=1` and `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1`). For a custom `ANTHROPIC_BASE_URL`, also set `CLAUDE_CODE_PROPAGATE_TRACEPARENT=1`; the direct Anthropic route does not require that extra flag. See [Claude tracing](https://code.claude.com/docs/en/monitoring-usage#traces-beta).
- **Qwen Code**: Gates propagation on telemetry and `outboundCorrelation.propagateTraceContext`. Its [shell context](https://github.com/QwenLM/qwen-code/blob/94104d5565b1d45de3d5e724215410fa26582ec7/packages/core/src/services/shellContextEnv.ts#L115) is prepared per session. A trace ID is not a conversation ID.

## Intentional exclusions

- **Credentials, configuration, and workspace IDs**: `COPILOT_GITHUB_TOKEN`, `COPILOT_MODEL`, `COPILOT_ALLOW_ALL`, bare `REPL_ID`, and non-`"1"` `GROK_AGENT` profile values do not trigger detection. Credentials and configuration flags do not establish agent execution, and matching a token would also expose it in detection output. In Grok Build, [`GROK_AGENT` doubles as a profile selector](https://docs.x.ai/build/settings/reference#environment-variables), while agent-spawned terminals explicitly force `GROK_AGENT=1` (`apply_grok_agent_marker`); accordingly only exact `GROK_AGENT=1` matches `GrokBuild`, while arbitrary profile values remain ignored. `GrokCli` and `Replit` remain available through their generic `AI_AGENT` / `AGENT` names (`grok` / `grok-cli` and `replit`).
- **DeepSeek Harness ambient/config vars**: `DSH_SESSION_ID` alone does not trigger detection because the [human web terminal also receives it](https://github.com/deepseek-ai/deepseek-harness/blob/00102833dfaee1da9f48a3a8eae9d34005a75218/packages/api/terminal-controller/src/index.ts#L346). `DEEPSEEK_API_KEY`, `DSH_HOME`, `DSH_PROFILE`, and `DSH_PROFILE_DIR` are not identity rules. Model selection in another harness does not identify that harness as DeepSeek Harness or Qwen Code.
- **Qwen Live Harness**: Qwen Live Harness delegates to other coding harnesses. Its settings and `QWEN_CODE_NO_RELAUNCH` do not establish Qwen Code execution or a separate Qwen Live identity; the underlying executor is identified when its own marker is present.
- **Ambient editor and shell variables**: Bare `CURSOR_TRACE_ID` (without legacy `PAGER` override), bare `ZED_TERM` (without ACP pager overrides), `CODEIUM_EDITOR_APP_ROOT`, `FX_HOME` / `FX_MODEL` / `FX_THEME`, `AGENT_SESSION_ID` alone, `JARVIS_SESSION_ID` alone, `CLAUDE_SESSION_ID` / `CLAUDE_PROJECT_DIR` alone, and single Kiro FIFO variables (`AGENT_CONTEXT_OUT` or `AGENT_DISPLAY_OUT` alone) are intentionally ignored.

## Evidence and remaining gaps

The [captured inventory](../tests/harnesses/inventory/observed.json) records exact environments captured from real command tools using a scripted provider. The [harness README](../tests/harnesses/README.md) explains how to replay it against the detector, and the [discovery report](../tests/harnesses/discovery.md) documents pinned versions, controls, and scope limits.

- **Observed live harness captures** include DeepSeek Harness, Hermes Agent, OpenClaw, Kilo Code, Junie, and VTCode.
- **Documentation- and source-backed rules** (such as Grok Build and many IDE/cloud harnesses) rely on vendor changelogs, official docs, or upstream source code without a live probe in the captured inventory. Controlled runs and source inspection do not cover every installed version, OS, IDE surface, human-command path, nested invocation, or resumed session.
- **Known gaps**:
  - **Cline CLI**: Observed wrapper/connector variables also appear in a non-agent command control, leaving a CLI detection gap.
  - **Goose (historical gap in 1.27–1.5x)**: Goose 1.27–1.5x exposed only generic `AGENT_SESSION_ID` plus inherited provider/model configuration; Goose 1.60.0+ restored `AGENT=goose` and `GOOSE_TERMINAL=1` for developer shell commands (verified in `observed.json` at Goose 1.63.0).
  - **Junie**: `JUNIE_SHIM_PATH` identifies launcher ancestry; interactive human-command controls remain inconclusive.
  - **Legacy rule evidence**: Older community-contributed rules remain subject to ongoing evidence review in [issue #5](https://github.com/sdairs/is-ai-agent/issues/5).
