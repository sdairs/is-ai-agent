// @generated amalgamated single-header by scripts/generate.py from spec/rules.json and cpp/include/is_ai_agent/is_ai_agent.hpp — do not edit by hand.
// Header-only C++17 library to detect whether the current process is being
// invoked by an AI coding agent, and identify which one.
//
// Zero external dependencies. Define IS_AI_AGENT_NO_FILESYSTEM before
// including this header to disable <filesystem> usage completely.
#pragma once
#ifndef IS_AI_AGENT_IS_AI_AGENT_HPP
#define IS_AI_AGENT_IS_AI_AGENT_HPP

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <variant>
#include <vector>

#ifndef IS_AI_AGENT_NO_FILESYSTEM
#include <filesystem>
#include <system_error>
#endif

// --- Begin generated.hpp (inlined) ---
namespace is_ai_agent {

/// Canonical identifier for a known agent, or AgentId::Unknown when an
/// agent is present but its specific identity cannot be determined.
enum class AgentId {
    /// Anthropic's Claude Code CLI.
    ClaudeCode,
    /// Cursor IDE or CLI agent surface.
    Cursor,
    /// Cursor CLI agent execution context.
    CursorCli,
    /// Google's Gemini CLI.
    GeminiCli,
    /// OpenAI Codex CLI.
    Codex,
    /// Augment Code agent.
    Augment,
    /// Cline coding agent.
    Cline,
    /// OpenCode CLI / TUI.
    OpenCode,
    /// ByteDance TRAE AI.
    Trae,
    /// Goose coding agent.
    Goose,
    /// Sourcegraph Amp.
    Amp,
    /// Cognition Devin.
    Devin,
    /// Replit Agent.
    Replit,
    /// Google Antigravity.
    Antigravity,
    /// GitHub Copilot (VS Code, CLI, App, Cloud).
    GitHubCopilot,
    /// Charm Crush CLI.
    Crush,
    /// Alibaba Qwen Code CLI (Gemini CLI fork).
    QwenCode,
    /// iFlow CLI.
    IflowCli,
    /// Amazon Q Developer CLI.
    AmazonQCli,
    /// Roo Code.
    RooCode,
    /// Claude Code driven by Anthropic's Cowork desktop app.
    Cowork,
    /// Tencent CodeBuddy, a Claude Code derivative.
    CodeBuddy,
    /// Legacy Grok CLI identity, available through explicit generic aliases.
    GrokCli,
    /// xAI's official Grok Build.
    GrokBuild,
    /// DeepSeek Harness (`dsh`).
    DeepSeekHarness,
    /// Nous Research Hermes Agent.
    Hermes,
    /// OpenClaw.
    OpenClaw,
    /// Kilo Code CLI (OpenCode fork).
    KiloCode,
    /// JetBrains Junie.
    Junie,
    /// VTCode CLI.
    VTCode,
    /// Warp's agent mode (internally "Oz").
    Warp,
    /// Pi coding agent.
    Pi,
    /// AWS Kiro IDE / CLI.
    Kiro,
    /// Firebender coding agent.
    Firebender,
    /// OpenHands coding agent.
    OpenHands,
    /// Volcengine veCLI, a Gemini CLI fork.
    VeCli,
    /// Vercel v0.
    V0,
    /// Vercel Labs `fx` coding agent CLI.
    Fx,
    /// Moonshot AI Kimi Code CLI.
    KimiCode,
    /// Mistral AI Vibe CLI.
    MistralVibe,
    /// Letta Code CLI.
    LettaCode,
    /// Autohand Code CLI.
    Autohand,
    /// Xiaomi MiMo Code (OpenCode fork).
    MimoCode,
    /// Alibaba Qoder CLI.
    QoderCli,
    /// MiniMax Code (Mavis).
    MiniMaxCode,
    /// Meta Muse Code CLI (distinct from personal agent Meta Muse).
    MuseCode,
    /// Z.AI ZCode.
    ZCode,
    /// Factory Droid CLI.
    Droid,
    /// Oh My Pi (`omp`, Pi fork).
    OhMyPi,
    /// Aider coding assistant.
    Aider,
    /// Zed editor agent mode.
    Zed,
    /// CodeWhale coding agent.
    CodeWhale,
    /// SandBase Harness.
    SandBaseHarness,
    /// Claw Code CLI (declaration-only via `AI_AGENT` / `AGENT`).
    ClawCode,
    /// Reasonix CLI (declaration-only via `AI_AGENT` / `AGENT`).
    Reasonix,
    /// LangChain Deep Agents Code (`dcode`).
    DeepAgents,
    /// Prime Intellect Prime Agent (declaration-only via `AI_AGENT` / `AGENT`).
    PrimeAgent,
    /// jcode CLI (declaration-only via `AI_AGENT` / `AGENT`).
    Jcode,
    /// Codebuff / Freebuff CLI (declaration-only via `AI_AGENT` / `AGENT`).
    Codebuff,
    /// PipeNetwork `hi` CLI (declaration-only via `AI_AGENT` / `AGENT`).
    Hi,
    /// HKUDS nanobot (declaration-only via `AI_AGENT` / `AGENT`).
    Nanobot,
    /// ZeroClaw (declaration-only via `AI_AGENT` / `AGENT`).
    ZeroClaw,
    /// NanoClaw (declaration-only via `AI_AGENT` / `AGENT`).
    NanoClaw,
    /// PicoClaw (declaration-only via `AI_AGENT` / `AGENT`).
    PicoClaw,
    /// IronClaw (declaration-only via `AI_AGENT` / `AGENT`).
    IronClaw,
    /// xAI Grok Bot (distinct from Grok Build and legacy Grok CLI).
    GrokBot,
    /// Alibaba QwenWork.
    QwenWork,
    /// Tencent WorkBuddy.
    WorkBuddy,
    /// Meta personal agent Muse (codename Hatch; distinct from Muse Code).
    Muse,
    /// Manus desktop / personal agent Cue.
    Cue,
    /// Manus agent harness.
    Manus,
    /// ByteDance Doubao Work.
    DoubaoWork,
    /// Apodex Frontier Agent.
    FrontierAgent,
    /// Instinct cloud agent harness.
    Instinct,
    /// Today task-command sandbox harness.
    Today,
    /// Google Tasks in Gemini desktop app.
    GeminiTasks,
    /// Google Jules cloud coding VM.
    Jules,
    /// Windsurf Cascade terminal.
    Windsurf,
    /// AstrBot CLI.
    AstrBot,
    /// Microsoft Freehand coding agent harness.
    Freehand,
    /// Pydantic AI Pax coding agent (declaration-only via `AI_AGENT` / `AGENT`).
    Pax,
    /// An agent signal was detected, but its specific identity is not known.
    Unknown,
};

inline constexpr std::array<AgentId, 81> kAllAgentIds = {{
    AgentId::ClaudeCode,
    AgentId::Cursor,
    AgentId::CursorCli,
    AgentId::GeminiCli,
    AgentId::Codex,
    AgentId::Augment,
    AgentId::Cline,
    AgentId::OpenCode,
    AgentId::Trae,
    AgentId::Goose,
    AgentId::Amp,
    AgentId::Devin,
    AgentId::Replit,
    AgentId::Antigravity,
    AgentId::GitHubCopilot,
    AgentId::Crush,
    AgentId::QwenCode,
    AgentId::IflowCli,
    AgentId::AmazonQCli,
    AgentId::RooCode,
    AgentId::Cowork,
    AgentId::CodeBuddy,
    AgentId::GrokCli,
    AgentId::GrokBuild,
    AgentId::DeepSeekHarness,
    AgentId::Hermes,
    AgentId::OpenClaw,
    AgentId::KiloCode,
    AgentId::Junie,
    AgentId::VTCode,
    AgentId::Warp,
    AgentId::Pi,
    AgentId::Kiro,
    AgentId::Firebender,
    AgentId::OpenHands,
    AgentId::VeCli,
    AgentId::V0,
    AgentId::Fx,
    AgentId::KimiCode,
    AgentId::MistralVibe,
    AgentId::LettaCode,
    AgentId::Autohand,
    AgentId::MimoCode,
    AgentId::QoderCli,
    AgentId::MiniMaxCode,
    AgentId::MuseCode,
    AgentId::ZCode,
    AgentId::Droid,
    AgentId::OhMyPi,
    AgentId::Aider,
    AgentId::Zed,
    AgentId::CodeWhale,
    AgentId::SandBaseHarness,
    AgentId::ClawCode,
    AgentId::Reasonix,
    AgentId::DeepAgents,
    AgentId::PrimeAgent,
    AgentId::Jcode,
    AgentId::Codebuff,
    AgentId::Hi,
    AgentId::Nanobot,
    AgentId::ZeroClaw,
    AgentId::NanoClaw,
    AgentId::PicoClaw,
    AgentId::IronClaw,
    AgentId::GrokBot,
    AgentId::QwenWork,
    AgentId::WorkBuddy,
    AgentId::Muse,
    AgentId::Cue,
    AgentId::Manus,
    AgentId::DoubaoWork,
    AgentId::FrontierAgent,
    AgentId::Instinct,
    AgentId::Today,
    AgentId::GeminiTasks,
    AgentId::Jules,
    AgentId::Windsurf,
    AgentId::AstrBot,
    AgentId::Freehand,
    AgentId::Pax,
}};

inline constexpr const std::array<AgentId, 81>& all_agent_ids() noexcept {
    return kAllAgentIds;
}

inline constexpr bool is_known(AgentId id) noexcept {
    return id != AgentId::Unknown;
}

inline constexpr std::string_view to_string(AgentId id) noexcept {
    switch (id) {
        case AgentId::ClaudeCode: return std::string_view("claude-code", 11);
        case AgentId::Cursor: return std::string_view("cursor", 6);
        case AgentId::CursorCli: return std::string_view("cursor-cli", 10);
        case AgentId::GeminiCli: return std::string_view("gemini-cli", 10);
        case AgentId::Codex: return std::string_view("codex", 5);
        case AgentId::Augment: return std::string_view("augment", 7);
        case AgentId::Cline: return std::string_view("cline", 5);
        case AgentId::OpenCode: return std::string_view("opencode", 8);
        case AgentId::Trae: return std::string_view("trae", 4);
        case AgentId::Goose: return std::string_view("goose", 5);
        case AgentId::Amp: return std::string_view("amp", 3);
        case AgentId::Devin: return std::string_view("devin", 5);
        case AgentId::Replit: return std::string_view("replit", 6);
        case AgentId::Antigravity: return std::string_view("antigravity", 11);
        case AgentId::GitHubCopilot: return std::string_view("github-copilot", 14);
        case AgentId::Crush: return std::string_view("crush", 5);
        case AgentId::QwenCode: return std::string_view("qwen-code", 9);
        case AgentId::IflowCli: return std::string_view("iflow-cli", 9);
        case AgentId::AmazonQCli: return std::string_view("amazon-q-cli", 12);
        case AgentId::RooCode: return std::string_view("roo-code", 8);
        case AgentId::Cowork: return std::string_view("cowork", 6);
        case AgentId::CodeBuddy: return std::string_view("codebuddy", 9);
        case AgentId::GrokCli: return std::string_view("grok-cli", 8);
        case AgentId::GrokBuild: return std::string_view("grok-build", 10);
        case AgentId::DeepSeekHarness: return std::string_view("deepseek-harness", 16);
        case AgentId::Hermes: return std::string_view("hermes-agent", 12);
        case AgentId::OpenClaw: return std::string_view("openclaw", 8);
        case AgentId::KiloCode: return std::string_view("kilo-code", 9);
        case AgentId::Junie: return std::string_view("junie", 5);
        case AgentId::VTCode: return std::string_view("vtcode", 6);
        case AgentId::Warp: return std::string_view("warp", 4);
        case AgentId::Pi: return std::string_view("pi", 2);
        case AgentId::Kiro: return std::string_view("kiro", 4);
        case AgentId::Firebender: return std::string_view("firebender", 10);
        case AgentId::OpenHands: return std::string_view("openhands", 9);
        case AgentId::VeCli: return std::string_view("vecli", 5);
        case AgentId::V0: return std::string_view("v0", 2);
        case AgentId::Fx: return std::string_view("fx", 2);
        case AgentId::KimiCode: return std::string_view("kimi-code", 9);
        case AgentId::MistralVibe: return std::string_view("mistral-vibe", 12);
        case AgentId::LettaCode: return std::string_view("letta-code", 10);
        case AgentId::Autohand: return std::string_view("autohand", 8);
        case AgentId::MimoCode: return std::string_view("mimo-code", 9);
        case AgentId::QoderCli: return std::string_view("qoder-cli", 9);
        case AgentId::MiniMaxCode: return std::string_view("minimax-code", 12);
        case AgentId::MuseCode: return std::string_view("muse-code", 9);
        case AgentId::ZCode: return std::string_view("zcode", 5);
        case AgentId::Droid: return std::string_view("droid", 5);
        case AgentId::OhMyPi: return std::string_view("oh-my-pi", 8);
        case AgentId::Aider: return std::string_view("aider", 5);
        case AgentId::Zed: return std::string_view("zed", 3);
        case AgentId::CodeWhale: return std::string_view("codewhale", 9);
        case AgentId::SandBaseHarness: return std::string_view("sandbase-harness", 16);
        case AgentId::ClawCode: return std::string_view("claw-code", 9);
        case AgentId::Reasonix: return std::string_view("reasonix", 8);
        case AgentId::DeepAgents: return std::string_view("deepagents", 10);
        case AgentId::PrimeAgent: return std::string_view("prime-agent", 11);
        case AgentId::Jcode: return std::string_view("jcode", 5);
        case AgentId::Codebuff: return std::string_view("codebuff", 8);
        case AgentId::Hi: return std::string_view("hi", 2);
        case AgentId::Nanobot: return std::string_view("nanobot", 7);
        case AgentId::ZeroClaw: return std::string_view("zeroclaw", 8);
        case AgentId::NanoClaw: return std::string_view("nanoclaw", 8);
        case AgentId::PicoClaw: return std::string_view("picoclaw", 8);
        case AgentId::IronClaw: return std::string_view("ironclaw", 8);
        case AgentId::GrokBot: return std::string_view("grok-bot", 8);
        case AgentId::QwenWork: return std::string_view("qwenwork", 8);
        case AgentId::WorkBuddy: return std::string_view("workbuddy", 9);
        case AgentId::Muse: return std::string_view("muse", 4);
        case AgentId::Cue: return std::string_view("cue", 3);
        case AgentId::Manus: return std::string_view("manus", 5);
        case AgentId::DoubaoWork: return std::string_view("doubao-work", 11);
        case AgentId::FrontierAgent: return std::string_view("frontier-agent", 14);
        case AgentId::Instinct: return std::string_view("instinct", 8);
        case AgentId::Today: return std::string_view("today", 5);
        case AgentId::GeminiTasks: return std::string_view("gemini-tasks", 12);
        case AgentId::Jules: return std::string_view("jules", 5);
        case AgentId::Windsurf: return std::string_view("windsurf", 8);
        case AgentId::AstrBot: return std::string_view("astrbot", 7);
        case AgentId::Freehand: return std::string_view("freehand", 8);
        case AgentId::Pax: return std::string_view("pax", 3);
        case AgentId::Unknown: return std::string_view("unknown", 7);
    }
    return std::string_view("unknown", 7);
}

inline constexpr std::string_view agent_name(AgentId id) noexcept {
    switch (id) {
        case AgentId::ClaudeCode: return std::string_view("Claude Code", 11);
        case AgentId::Cursor: return std::string_view("Cursor", 6);
        case AgentId::CursorCli: return std::string_view("Cursor CLI", 10);
        case AgentId::GeminiCli: return std::string_view("Gemini CLI", 10);
        case AgentId::Codex: return std::string_view("OpenAI Codex", 12);
        case AgentId::Augment: return std::string_view("Augment", 7);
        case AgentId::Cline: return std::string_view("Cline", 5);
        case AgentId::OpenCode: return std::string_view("OpenCode", 8);
        case AgentId::Trae: return std::string_view("TRAE AI", 7);
        case AgentId::Goose: return std::string_view("Goose", 5);
        case AgentId::Amp: return std::string_view("Amp", 3);
        case AgentId::Devin: return std::string_view("Devin", 5);
        case AgentId::Replit: return std::string_view("Replit", 6);
        case AgentId::Antigravity: return std::string_view("Antigravity", 11);
        case AgentId::GitHubCopilot: return std::string_view("GitHub Copilot", 14);
        case AgentId::Crush: return std::string_view("Crush", 5);
        case AgentId::QwenCode: return std::string_view("Qwen Code", 9);
        case AgentId::IflowCli: return std::string_view("iFlow CLI", 9);
        case AgentId::AmazonQCli: return std::string_view("Amazon Q Developer CLI", 22);
        case AgentId::RooCode: return std::string_view("Roo Code", 8);
        case AgentId::Cowork: return std::string_view("Claude Cowork", 13);
        case AgentId::CodeBuddy: return std::string_view("CodeBuddy", 9);
        case AgentId::GrokCli: return std::string_view("Grok CLI", 8);
        case AgentId::GrokBuild: return std::string_view("Grok Build", 10);
        case AgentId::DeepSeekHarness: return std::string_view("DeepSeek Harness", 16);
        case AgentId::Hermes: return std::string_view("Hermes Agent", 12);
        case AgentId::OpenClaw: return std::string_view("OpenClaw", 8);
        case AgentId::KiloCode: return std::string_view("Kilo Code", 9);
        case AgentId::Junie: return std::string_view("Junie", 5);
        case AgentId::VTCode: return std::string_view("VTCode", 6);
        case AgentId::Warp: return std::string_view("Warp", 4);
        case AgentId::Pi: return std::string_view("Pi", 2);
        case AgentId::Kiro: return std::string_view("Kiro", 4);
        case AgentId::Firebender: return std::string_view("Firebender", 10);
        case AgentId::OpenHands: return std::string_view("OpenHands", 9);
        case AgentId::VeCli: return std::string_view("veCLI", 5);
        case AgentId::V0: return std::string_view("v0", 2);
        case AgentId::Fx: return std::string_view("fx", 2);
        case AgentId::KimiCode: return std::string_view("Kimi Code", 9);
        case AgentId::MistralVibe: return std::string_view("Mistral Vibe", 12);
        case AgentId::LettaCode: return std::string_view("Letta Code", 10);
        case AgentId::Autohand: return std::string_view("Autohand Code", 13);
        case AgentId::MimoCode: return std::string_view("MiMo Code", 9);
        case AgentId::QoderCli: return std::string_view("Qoder CLI", 9);
        case AgentId::MiniMaxCode: return std::string_view("MiniMax Code", 12);
        case AgentId::MuseCode: return std::string_view("Muse Code", 9);
        case AgentId::ZCode: return std::string_view("ZCode", 5);
        case AgentId::Droid: return std::string_view("Factory Droid", 13);
        case AgentId::OhMyPi: return std::string_view("Oh My Pi", 8);
        case AgentId::Aider: return std::string_view("Aider", 5);
        case AgentId::Zed: return std::string_view("Zed", 3);
        case AgentId::CodeWhale: return std::string_view("CodeWhale", 9);
        case AgentId::SandBaseHarness: return std::string_view("SandBase Harness", 16);
        case AgentId::ClawCode: return std::string_view("Claw Code", 9);
        case AgentId::Reasonix: return std::string_view("Reasonix", 8);
        case AgentId::DeepAgents: return std::string_view("Deep Agents", 11);
        case AgentId::PrimeAgent: return std::string_view("Prime Agent", 11);
        case AgentId::Jcode: return std::string_view("jcode", 5);
        case AgentId::Codebuff: return std::string_view("Codebuff", 8);
        case AgentId::Hi: return std::string_view("hi", 2);
        case AgentId::Nanobot: return std::string_view("nanobot", 7);
        case AgentId::ZeroClaw: return std::string_view("ZeroClaw", 8);
        case AgentId::NanoClaw: return std::string_view("NanoClaw", 8);
        case AgentId::PicoClaw: return std::string_view("PicoClaw", 8);
        case AgentId::IronClaw: return std::string_view("IronClaw", 8);
        case AgentId::GrokBot: return std::string_view("Grok Bot", 8);
        case AgentId::QwenWork: return std::string_view("QwenWork", 8);
        case AgentId::WorkBuddy: return std::string_view("WorkBuddy", 9);
        case AgentId::Muse: return std::string_view("Muse", 4);
        case AgentId::Cue: return std::string_view("Cue", 3);
        case AgentId::Manus: return std::string_view("Manus", 5);
        case AgentId::DoubaoWork: return std::string_view("Doubao Work", 11);
        case AgentId::FrontierAgent: return std::string_view("Frontier Agent", 14);
        case AgentId::Instinct: return std::string_view("Instinct", 8);
        case AgentId::Today: return std::string_view("Today", 5);
        case AgentId::GeminiTasks: return std::string_view("Tasks in Gemini", 15);
        case AgentId::Jules: return std::string_view("Jules", 5);
        case AgentId::Windsurf: return std::string_view("Windsurf", 8);
        case AgentId::AstrBot: return std::string_view("AstrBot", 7);
        case AgentId::Freehand: return std::string_view("Freehand", 8);
        case AgentId::Pax: return std::string_view("Pax", 3);
        case AgentId::Unknown: return std::string_view("AI agent", 8);
    }
    return std::string_view("AI agent", 8);
}

inline std::vector<std::string_view> agent_aliases(AgentId id) {
    switch (id) {
        case AgentId::ClaudeCode: return {std::string_view("claude-code", 11), std::string_view("claude", 6), std::string_view("claudecode", 10), std::string_view("claude_code", 11)};
        case AgentId::Cursor: return {std::string_view("cursor", 6)};
        case AgentId::CursorCli: return {std::string_view("cursor-cli", 10)};
        case AgentId::GeminiCli: return {std::string_view("gemini-cli", 10), std::string_view("gemini", 6), std::string_view("gemini_cli", 10)};
        case AgentId::Codex: return {std::string_view("codex", 5), std::string_view("codex-cli", 9), std::string_view("codex_cli", 9)};
        case AgentId::Augment: return {std::string_view("augment", 7), std::string_view("augment-cli", 11), std::string_view("auggie", 6)};
        case AgentId::Cline: return {std::string_view("cline", 5)};
        case AgentId::OpenCode: return {std::string_view("opencode", 8), std::string_view("open_code", 9)};
        case AgentId::Trae: return {std::string_view("trae", 4)};
        case AgentId::Goose: return {std::string_view("goose", 5)};
        case AgentId::Amp: return {std::string_view("amp", 3)};
        case AgentId::Devin: return {std::string_view("devin", 5)};
        case AgentId::Replit: return {std::string_view("replit", 6)};
        case AgentId::Antigravity: return {std::string_view("antigravity", 11)};
        case AgentId::GitHubCopilot: return {std::string_view("github-copilot", 14), std::string_view("copilot", 7), std::string_view("copilot-cli", 11), std::string_view("github_copilot", 14), std::string_view("github-copilot-cli", 18), std::string_view("github_copilot_vscode_agent", 27), std::string_view("github_copilot_app_agent", 24), std::string_view("github_copilot_cloud_agent", 26)};
        case AgentId::Crush: return {std::string_view("crush", 5)};
        case AgentId::QwenCode: return {std::string_view("qwen-code", 9), std::string_view("qwen", 4), std::string_view("qwencode", 8)};
        case AgentId::IflowCli: return {std::string_view("iflow-cli", 9), std::string_view("iflow", 5)};
        case AgentId::AmazonQCli: return {std::string_view("amazon-q-cli", 12), std::string_view("amazonq", 7), std::string_view("amazon-q", 8)};
        case AgentId::RooCode: return {std::string_view("roo-code", 8), std::string_view("roo", 3), std::string_view("roocode", 7)};
        case AgentId::Cowork: return {std::string_view("cowork", 6), std::string_view("claude-cowork", 13)};
        case AgentId::CodeBuddy: return {std::string_view("codebuddy", 9)};
        case AgentId::GrokCli: return {std::string_view("grok-cli", 8), std::string_view("grok", 4)};
        case AgentId::GrokBuild: return {std::string_view("grok-build", 10)};
        case AgentId::DeepSeekHarness: return {std::string_view("deepseek-harness", 16), std::string_view("dsh", 3)};
        case AgentId::Hermes: return {std::string_view("hermes-agent", 12), std::string_view("hermes", 6)};
        case AgentId::OpenClaw: return {std::string_view("openclaw", 8)};
        case AgentId::KiloCode: return {std::string_view("kilo-code", 9), std::string_view("kilo", 4), std::string_view("kilocode", 8)};
        case AgentId::Junie: return {std::string_view("junie", 5)};
        case AgentId::VTCode: return {std::string_view("vtcode", 6)};
        case AgentId::Warp: return {std::string_view("warp", 4), std::string_view("oz", 2)};
        case AgentId::Pi: return {std::string_view("pi", 2)};
        case AgentId::Kiro: return {std::string_view("kiro", 4), std::string_view("kiro-cli", 8)};
        case AgentId::Firebender: return {std::string_view("firebender", 10)};
        case AgentId::OpenHands: return {std::string_view("openhands", 9)};
        case AgentId::VeCli: return {std::string_view("vecli", 5)};
        case AgentId::V0: return {std::string_view("v0", 2)};
        case AgentId::Fx: return {std::string_view("fx", 2), std::string_view("vercel-fx", 9)};
        case AgentId::KimiCode: return {std::string_view("kimi-code", 9), std::string_view("kimi", 4), std::string_view("kimi-cli", 8)};
        case AgentId::MistralVibe: return {std::string_view("mistral-vibe", 12), std::string_view("vibe", 4)};
        case AgentId::LettaCode: return {std::string_view("letta-code", 10), std::string_view("letta", 5)};
        case AgentId::Autohand: return {std::string_view("autohand", 8), std::string_view("autohand-code", 13)};
        case AgentId::MimoCode: return {std::string_view("mimo-code", 9), std::string_view("mimocode", 8), std::string_view("mimo", 4)};
        case AgentId::QoderCli: return {std::string_view("qoder-cli", 9), std::string_view("qoder", 5), std::string_view("qodercli", 8), std::string_view("qoder-cn-cli", 12), std::string_view("qoder_cn_cli", 12)};
        case AgentId::MiniMaxCode: return {std::string_view("minimax-code", 12), std::string_view("minimax", 7), std::string_view("mcode", 5), std::string_view("mavis", 5)};
        case AgentId::MuseCode: return {std::string_view("muse-code", 9), std::string_view("musecode", 8)};
        case AgentId::ZCode: return {std::string_view("zcode", 5), std::string_view("z-code", 6)};
        case AgentId::Droid: return {std::string_view("droid", 5), std::string_view("factory-droid", 13), std::string_view("factory", 7)};
        case AgentId::OhMyPi: return {std::string_view("oh-my-pi", 8), std::string_view("omp", 3)};
        case AgentId::Aider: return {std::string_view("aider", 5)};
        case AgentId::Zed: return {std::string_view("zed", 3), std::string_view("zed-agent", 9)};
        case AgentId::CodeWhale: return {std::string_view("codewhale", 9)};
        case AgentId::SandBaseHarness: return {std::string_view("sandbase-harness", 16), std::string_view("sandbase", 8)};
        case AgentId::ClawCode: return {std::string_view("claw-code", 9), std::string_view("claw", 4)};
        case AgentId::Reasonix: return {std::string_view("reasonix", 8), std::string_view("deepseek-reasonix", 17)};
        case AgentId::DeepAgents: return {std::string_view("deepagents", 10), std::string_view("deep-agents", 11), std::string_view("deep-agents-code", 16), std::string_view("deepagents-code", 15), std::string_view("dcode", 5)};
        case AgentId::PrimeAgent: return {std::string_view("prime-agent", 11)};
        case AgentId::Jcode: return {std::string_view("jcode", 5)};
        case AgentId::Codebuff: return {std::string_view("codebuff", 8), std::string_view("freebuff", 8)};
        case AgentId::Hi: return {std::string_view("hi", 2)};
        case AgentId::Nanobot: return {std::string_view("nanobot", 7)};
        case AgentId::ZeroClaw: return {std::string_view("zeroclaw", 8), std::string_view("zero-claw", 9)};
        case AgentId::NanoClaw: return {std::string_view("nanoclaw", 8), std::string_view("nano-claw", 9)};
        case AgentId::PicoClaw: return {std::string_view("picoclaw", 8), std::string_view("pico-claw", 9)};
        case AgentId::IronClaw: return {std::string_view("ironclaw", 8), std::string_view("iron-claw", 9)};
        case AgentId::GrokBot: return {std::string_view("grok-bot", 8), std::string_view("grokbot", 7)};
        case AgentId::QwenWork: return {std::string_view("qwenwork", 8), std::string_view("qwen-work", 9)};
        case AgentId::WorkBuddy: return {std::string_view("workbuddy", 9), std::string_view("work-buddy", 10)};
        case AgentId::Muse: return {std::string_view("muse", 4), std::string_view("muse-agent", 10)};
        case AgentId::Cue: return {std::string_view("cue", 3)};
        case AgentId::Manus: return {std::string_view("manus", 5)};
        case AgentId::DoubaoWork: return {std::string_view("doubao-work", 11), std::string_view("doubaowork", 10)};
        case AgentId::FrontierAgent: return {std::string_view("frontier-agent", 14), std::string_view("apodex", 6)};
        case AgentId::Instinct: return {std::string_view("instinct", 8)};
        case AgentId::Today: return {std::string_view("today", 5)};
        case AgentId::GeminiTasks: return {std::string_view("gemini-tasks", 12), std::string_view("gemini-spark", 12)};
        case AgentId::Jules: return {std::string_view("jules", 5), std::string_view("google-jules", 12)};
        case AgentId::Windsurf: return {std::string_view("windsurf", 8), std::string_view("cascade", 7)};
        case AgentId::AstrBot: return {std::string_view("astrbot", 7)};
        case AgentId::Freehand: return {std::string_view("freehand", 8), std::string_view("freehand-ai", 11)};
        case AgentId::Pax: return {std::string_view("pax", 3), std::string_view("pydantic-ai-pax", 15)};
        case AgentId::Unknown: return {};
    }
    return {};
}

namespace detail {

enum class PredicateOp {
    Nonempty,
    Nonblank,
    Exact,
    TrimmedExact,
    Contains,
    All,
};

struct EnvPredicate {
    PredicateOp op;
    std::string_view var;
    std::string_view value;
    const EnvPredicate* children;
    std::size_t child_count;

    static constexpr EnvPredicate nonempty(std::string_view v) noexcept {
        return {PredicateOp::Nonempty, v, {}, nullptr, 0};
    }
    static constexpr EnvPredicate nonblank(std::string_view v) noexcept {
        return {PredicateOp::Nonblank, v, {}, nullptr, 0};
    }
    static constexpr EnvPredicate exact(std::string_view v, std::string_view val) noexcept {
        return {PredicateOp::Exact, v, val, nullptr, 0};
    }
    static constexpr EnvPredicate trimmed_exact(std::string_view v, std::string_view val) noexcept {
        return {PredicateOp::TrimmedExact, v, val, nullptr, 0};
    }
    static constexpr EnvPredicate contains(std::string_view v, std::string_view val) noexcept {
        return {PredicateOp::Contains, v, val, nullptr, 0};
    }
    template <std::size_t N>
    static constexpr EnvPredicate all(const EnvPredicate (&preds)[N]) noexcept {
        return {PredicateOp::All, {}, {}, preds, N};
    }
};

struct PredicateSpan {
    const EnvPredicate* data;
    std::size_t count;
};

struct AliasEntry {
    std::string_view alias;
    AgentId agent;
};

struct RuleEntry {
    EnvPredicate predicate;
    AgentId agent;
};

struct FileSignalEntry {
    std::string_view path;
    AgentId agent;
};

struct RefinementEntry {
    AgentId from;
    AgentId to;
    EnvPredicate predicate;
};

struct NearMissEntry {
    EnvPredicate when;
    EnvPredicate unless;
    std::string_view reason;
};

struct ScrubRemovalEntry {
    std::string_view var;
    EnvPredicate predicate;
};

inline constexpr std::array<AliasEntry, 157> kAliasTable = {{
    {std::string_view("aider", 5), AgentId::Aider},
    {std::string_view("amazon-q", 8), AgentId::AmazonQCli},
    {std::string_view("amazon-q-cli", 12), AgentId::AmazonQCli},
    {std::string_view("amazonq", 7), AgentId::AmazonQCli},
    {std::string_view("amp", 3), AgentId::Amp},
    {std::string_view("antigravity", 11), AgentId::Antigravity},
    {std::string_view("apodex", 6), AgentId::FrontierAgent},
    {std::string_view("astrbot", 7), AgentId::AstrBot},
    {std::string_view("auggie", 6), AgentId::Augment},
    {std::string_view("augment", 7), AgentId::Augment},
    {std::string_view("augment-cli", 11), AgentId::Augment},
    {std::string_view("autohand", 8), AgentId::Autohand},
    {std::string_view("autohand-code", 13), AgentId::Autohand},
    {std::string_view("cascade", 7), AgentId::Windsurf},
    {std::string_view("claude", 6), AgentId::ClaudeCode},
    {std::string_view("claude-code", 11), AgentId::ClaudeCode},
    {std::string_view("claude-cowork", 13), AgentId::Cowork},
    {std::string_view("claude_code", 11), AgentId::ClaudeCode},
    {std::string_view("claudecode", 10), AgentId::ClaudeCode},
    {std::string_view("claw", 4), AgentId::ClawCode},
    {std::string_view("claw-code", 9), AgentId::ClawCode},
    {std::string_view("cline", 5), AgentId::Cline},
    {std::string_view("codebuddy", 9), AgentId::CodeBuddy},
    {std::string_view("codebuff", 8), AgentId::Codebuff},
    {std::string_view("codewhale", 9), AgentId::CodeWhale},
    {std::string_view("codex", 5), AgentId::Codex},
    {std::string_view("codex-cli", 9), AgentId::Codex},
    {std::string_view("codex_cli", 9), AgentId::Codex},
    {std::string_view("copilot", 7), AgentId::GitHubCopilot},
    {std::string_view("copilot-cli", 11), AgentId::GitHubCopilot},
    {std::string_view("cowork", 6), AgentId::Cowork},
    {std::string_view("crush", 5), AgentId::Crush},
    {std::string_view("cue", 3), AgentId::Cue},
    {std::string_view("cursor", 6), AgentId::Cursor},
    {std::string_view("cursor-cli", 10), AgentId::CursorCli},
    {std::string_view("dcode", 5), AgentId::DeepAgents},
    {std::string_view("deep-agents", 11), AgentId::DeepAgents},
    {std::string_view("deep-agents-code", 16), AgentId::DeepAgents},
    {std::string_view("deepagents", 10), AgentId::DeepAgents},
    {std::string_view("deepagents-code", 15), AgentId::DeepAgents},
    {std::string_view("deepseek-harness", 16), AgentId::DeepSeekHarness},
    {std::string_view("deepseek-reasonix", 17), AgentId::Reasonix},
    {std::string_view("devin", 5), AgentId::Devin},
    {std::string_view("doubao-work", 11), AgentId::DoubaoWork},
    {std::string_view("doubaowork", 10), AgentId::DoubaoWork},
    {std::string_view("droid", 5), AgentId::Droid},
    {std::string_view("dsh", 3), AgentId::DeepSeekHarness},
    {std::string_view("factory", 7), AgentId::Droid},
    {std::string_view("factory-droid", 13), AgentId::Droid},
    {std::string_view("firebender", 10), AgentId::Firebender},
    {std::string_view("freebuff", 8), AgentId::Codebuff},
    {std::string_view("freehand", 8), AgentId::Freehand},
    {std::string_view("freehand-ai", 11), AgentId::Freehand},
    {std::string_view("frontier-agent", 14), AgentId::FrontierAgent},
    {std::string_view("fx", 2), AgentId::Fx},
    {std::string_view("gemini", 6), AgentId::GeminiCli},
    {std::string_view("gemini-cli", 10), AgentId::GeminiCli},
    {std::string_view("gemini-spark", 12), AgentId::GeminiTasks},
    {std::string_view("gemini-tasks", 12), AgentId::GeminiTasks},
    {std::string_view("gemini_cli", 10), AgentId::GeminiCli},
    {std::string_view("github-copilot", 14), AgentId::GitHubCopilot},
    {std::string_view("github-copilot-cli", 18), AgentId::GitHubCopilot},
    {std::string_view("github_copilot", 14), AgentId::GitHubCopilot},
    {std::string_view("github_copilot_app_agent", 24), AgentId::GitHubCopilot},
    {std::string_view("github_copilot_cloud_agent", 26), AgentId::GitHubCopilot},
    {std::string_view("github_copilot_vscode_agent", 27), AgentId::GitHubCopilot},
    {std::string_view("google-jules", 12), AgentId::Jules},
    {std::string_view("goose", 5), AgentId::Goose},
    {std::string_view("grok", 4), AgentId::GrokCli},
    {std::string_view("grok-bot", 8), AgentId::GrokBot},
    {std::string_view("grok-build", 10), AgentId::GrokBuild},
    {std::string_view("grok-cli", 8), AgentId::GrokCli},
    {std::string_view("grokbot", 7), AgentId::GrokBot},
    {std::string_view("hermes", 6), AgentId::Hermes},
    {std::string_view("hermes-agent", 12), AgentId::Hermes},
    {std::string_view("hi", 2), AgentId::Hi},
    {std::string_view("iflow", 5), AgentId::IflowCli},
    {std::string_view("iflow-cli", 9), AgentId::IflowCli},
    {std::string_view("instinct", 8), AgentId::Instinct},
    {std::string_view("iron-claw", 9), AgentId::IronClaw},
    {std::string_view("ironclaw", 8), AgentId::IronClaw},
    {std::string_view("jcode", 5), AgentId::Jcode},
    {std::string_view("jules", 5), AgentId::Jules},
    {std::string_view("junie", 5), AgentId::Junie},
    {std::string_view("kilo", 4), AgentId::KiloCode},
    {std::string_view("kilo-code", 9), AgentId::KiloCode},
    {std::string_view("kilocode", 8), AgentId::KiloCode},
    {std::string_view("kimi", 4), AgentId::KimiCode},
    {std::string_view("kimi-cli", 8), AgentId::KimiCode},
    {std::string_view("kimi-code", 9), AgentId::KimiCode},
    {std::string_view("kiro", 4), AgentId::Kiro},
    {std::string_view("kiro-cli", 8), AgentId::Kiro},
    {std::string_view("letta", 5), AgentId::LettaCode},
    {std::string_view("letta-code", 10), AgentId::LettaCode},
    {std::string_view("manus", 5), AgentId::Manus},
    {std::string_view("mavis", 5), AgentId::MiniMaxCode},
    {std::string_view("mcode", 5), AgentId::MiniMaxCode},
    {std::string_view("mimo", 4), AgentId::MimoCode},
    {std::string_view("mimo-code", 9), AgentId::MimoCode},
    {std::string_view("mimocode", 8), AgentId::MimoCode},
    {std::string_view("minimax", 7), AgentId::MiniMaxCode},
    {std::string_view("minimax-code", 12), AgentId::MiniMaxCode},
    {std::string_view("mistral-vibe", 12), AgentId::MistralVibe},
    {std::string_view("muse", 4), AgentId::Muse},
    {std::string_view("muse-agent", 10), AgentId::Muse},
    {std::string_view("muse-code", 9), AgentId::MuseCode},
    {std::string_view("musecode", 8), AgentId::MuseCode},
    {std::string_view("nano-claw", 9), AgentId::NanoClaw},
    {std::string_view("nanobot", 7), AgentId::Nanobot},
    {std::string_view("nanoclaw", 8), AgentId::NanoClaw},
    {std::string_view("oh-my-pi", 8), AgentId::OhMyPi},
    {std::string_view("omp", 3), AgentId::OhMyPi},
    {std::string_view("open_code", 9), AgentId::OpenCode},
    {std::string_view("openclaw", 8), AgentId::OpenClaw},
    {std::string_view("opencode", 8), AgentId::OpenCode},
    {std::string_view("openhands", 9), AgentId::OpenHands},
    {std::string_view("oz", 2), AgentId::Warp},
    {std::string_view("pax", 3), AgentId::Pax},
    {std::string_view("pi", 2), AgentId::Pi},
    {std::string_view("pico-claw", 9), AgentId::PicoClaw},
    {std::string_view("picoclaw", 8), AgentId::PicoClaw},
    {std::string_view("prime-agent", 11), AgentId::PrimeAgent},
    {std::string_view("pydantic-ai-pax", 15), AgentId::Pax},
    {std::string_view("qoder", 5), AgentId::QoderCli},
    {std::string_view("qoder-cli", 9), AgentId::QoderCli},
    {std::string_view("qoder-cn-cli", 12), AgentId::QoderCli},
    {std::string_view("qoder_cn_cli", 12), AgentId::QoderCli},
    {std::string_view("qodercli", 8), AgentId::QoderCli},
    {std::string_view("qwen", 4), AgentId::QwenCode},
    {std::string_view("qwen-code", 9), AgentId::QwenCode},
    {std::string_view("qwen-work", 9), AgentId::QwenWork},
    {std::string_view("qwencode", 8), AgentId::QwenCode},
    {std::string_view("qwenwork", 8), AgentId::QwenWork},
    {std::string_view("reasonix", 8), AgentId::Reasonix},
    {std::string_view("replit", 6), AgentId::Replit},
    {std::string_view("roo", 3), AgentId::RooCode},
    {std::string_view("roo-code", 8), AgentId::RooCode},
    {std::string_view("roocode", 7), AgentId::RooCode},
    {std::string_view("sandbase", 8), AgentId::SandBaseHarness},
    {std::string_view("sandbase-harness", 16), AgentId::SandBaseHarness},
    {std::string_view("today", 5), AgentId::Today},
    {std::string_view("trae", 4), AgentId::Trae},
    {std::string_view("v0", 2), AgentId::V0},
    {std::string_view("vecli", 5), AgentId::VeCli},
    {std::string_view("vercel-fx", 9), AgentId::Fx},
    {std::string_view("vibe", 4), AgentId::MistralVibe},
    {std::string_view("vtcode", 6), AgentId::VTCode},
    {std::string_view("warp", 4), AgentId::Warp},
    {std::string_view("windsurf", 8), AgentId::Windsurf},
    {std::string_view("work-buddy", 10), AgentId::WorkBuddy},
    {std::string_view("workbuddy", 9), AgentId::WorkBuddy},
    {std::string_view("z-code", 6), AgentId::ZCode},
    {std::string_view("zcode", 5), AgentId::ZCode},
    {std::string_view("zed", 3), AgentId::Zed},
    {std::string_view("zed-agent", 9), AgentId::Zed},
    {std::string_view("zero-claw", 9), AgentId::ZeroClaw},
    {std::string_view("zeroclaw", 8), AgentId::ZeroClaw},
}};

inline constexpr std::array<std::string_view, 2> kGenericVars = {{
    std::string_view("AI_AGENT", 8),
    std::string_view("AGENT", 5),
}};

inline constexpr std::array<std::string_view, 4> kFalsyValues = {{
    std::string_view("0", 1),
    std::string_view("false", 5),
    std::string_view("no", 2),
    std::string_view("off", 3),
}};

inline constexpr std::array<std::string_view, 4> kTruthyValues = {{
    std::string_view("1", 1),
    std::string_view("true", 4),
    std::string_view("yes", 3),
    std::string_view("on", 2),
}};

inline constexpr std::string_view kTraceparentVar = std::string_view("TRACEPARENT", 11);

inline constexpr EnvPredicate kPredGroup_0[] = {
    EnvPredicate::nonblank(std::string_view("SAND_MANIFEST_V2", 16)),
    EnvPredicate::nonblank(std::string_view("CURSOR_AGENT", 12)),
    EnvPredicate::nonblank(std::string_view("SAND_SUPERVISOR_ENABLED", 23)),
};

inline constexpr EnvPredicate kPredGroup_1[] = {
    EnvPredicate::nonempty(std::string_view("AGENT_CONTEXT_OUT", 17)),
    EnvPredicate::nonempty(std::string_view("AGENT_DISPLAY_OUT", 17)),
};

inline constexpr EnvPredicate kPredGroup_2[] = {
    EnvPredicate::nonempty(std::string_view("CURSOR_TRACE_ID", 15)),
    EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("head -n 10000 | cat", 19)),
};

inline constexpr EnvPredicate kPredGroup_3[] = {
    EnvPredicate::exact(std::string_view("USER", 4), std::string_view("swebot", 6)),
    EnvPredicate::exact(std::string_view("HOME", 4), std::string_view("/home/jules", 11)),
};

inline constexpr EnvPredicate kPredGroup_4[] = {
    EnvPredicate::exact(std::string_view("TERM_PROGRAM", 12), std::string_view("zed", 3)),
    EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("", 0)),
    EnvPredicate::exact(std::string_view("GIT_PAGER", 9), std::string_view("cat", 3)),
};

inline constexpr EnvPredicate kPredGroup_5[] = {
    EnvPredicate::exact(std::string_view("ZED_TERM", 8), std::string_view("true", 4)),
    EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("", 0)),
    EnvPredicate::exact(std::string_view("GIT_PAGER", 9), std::string_view("cat", 3)),
};

inline constexpr EnvPredicate kPredGroup_6[] = {
    EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("", 0)),
    EnvPredicate::exact(std::string_view("GIT_PAGER", 9), std::string_view("cat", 3)),
};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_ClaudeCode = {{
    EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_SESSION_ID", 22)),
}};

inline constexpr std::array<EnvPredicate, 2> kSessionRules_Cursor = {{
    EnvPredicate::nonblank(std::string_view("CURSOR_CONVERSATION_ID", 22)),
    EnvPredicate::nonempty(std::string_view("CURSOR_TRACE_ID", 15)),
}};

inline constexpr std::array<EnvPredicate, 2> kSessionRules_CursorCli = {{
    EnvPredicate::nonblank(std::string_view("CURSOR_CONVERSATION_ID", 22)),
    EnvPredicate::nonempty(std::string_view("CURSOR_TRACE_ID", 15)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Codex = {{
    EnvPredicate::nonempty(std::string_view("CODEX_THREAD_ID", 15)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Cline = {{
    EnvPredicate::nonempty(std::string_view("CLINE_TASK_ID", 13)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_OpenCode = {{
    EnvPredicate::nonblank(std::string_view("OPENCODE_SESSION_ID", 19)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Goose = {{
    EnvPredicate::nonblank(std::string_view("AGENT_SESSION_ID", 16)),
}};

inline constexpr std::array<EnvPredicate, 2> kSessionRules_Amp = {{
    EnvPredicate::nonempty(std::string_view("AMP_CURRENT_THREAD_ID", 21)),
    EnvPredicate::nonempty(std::string_view("AGENT_THREAD_ID", 15)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Antigravity = {{
    EnvPredicate::nonblank(std::string_view("ANTIGRAVITY_TRAJECTORY_ID", 25)),
}};

inline constexpr std::array<EnvPredicate, 2> kSessionRules_GitHubCopilot = {{
    EnvPredicate::nonempty(std::string_view("COPILOT_AGENT_SESSION_ID", 24)),
    EnvPredicate::nonempty(std::string_view("COPILOT_AGENT_JOB_ID", 20)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Crush = {{
    EnvPredicate::nonblank(std::string_view("CRUSH_SESSION_ID", 16)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_QwenCode = {{
    EnvPredicate::nonempty(std::string_view("QWEN_CODE_SESSION_ID", 20)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_RooCode = {{
    EnvPredicate::nonempty(std::string_view("ROO_CODE_TASK_ID", 16)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Cowork = {{
    EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_SESSION_ID", 22)),
}};

inline constexpr std::array<EnvPredicate, 2> kSessionRules_CodeBuddy = {{
    EnvPredicate::nonempty(std::string_view("CODEBUDDY_SESSION_ID", 20)),
    EnvPredicate::nonempty(std::string_view("CLAUDE_SESSION_ID", 17)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_GrokBuild = {{
    EnvPredicate::nonblank(std::string_view("GROK_SESSION_ID", 15)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_DeepSeekHarness = {{
    EnvPredicate::nonblank(std::string_view("DSH_SESSION_ID", 14)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Hermes = {{
    EnvPredicate::nonblank(std::string_view("HERMES_SESSION_ID", 17)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Warp = {{
    EnvPredicate::nonempty(std::string_view("OZ_RUN_ID", 9)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Pi = {{
    EnvPredicate::nonblank(std::string_view("PI_SESSION_ID", 13)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Kiro = {{
    EnvPredicate::nonblank(std::string_view("KIRO_SESSION_ID", 15)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Fx = {{
    EnvPredicate::nonblank(std::string_view("FX_SESSION_ID", 13)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_KimiCode = {{
    EnvPredicate::nonblank(std::string_view("KIMI_CODE_SESSION_ID", 20)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_LettaCode = {{
    EnvPredicate::nonblank(std::string_view("LETTA_CONVERSATION_ID", 21)),
}};

inline constexpr std::array<EnvPredicate, 2> kSessionRules_QoderCli = {{
    EnvPredicate::nonblank(std::string_view("QODER_SESSION_ID", 16)),
    EnvPredicate::nonblank(std::string_view("QODERCN_SESSION_ID", 18)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_ZCode = {{
    EnvPredicate::nonblank(std::string_view("ZCODE_SESSION_ID", 16)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Droid = {{
    EnvPredicate::nonblank(std::string_view("FACTORY_SESSION_ID", 18)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_OhMyPi = {{
    EnvPredicate::nonblank(std::string_view("PI_SESSION_ID", 13)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_CodeWhale = {{
    EnvPredicate::nonblank(std::string_view("CODEWHALE_AGENT_THREAD_ID", 25)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_GrokBot = {{
    EnvPredicate::nonblank(std::string_view("CURSOR_CONVERSATION_ID", 22)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_Muse = {{
    EnvPredicate::nonblank(std::string_view("JARVIS_SESSION_ID", 17)),
}};

inline constexpr std::array<EnvPredicate, 1> kSessionRules_FrontierAgent = {{
    EnvPredicate::nonblank(std::string_view("APODEX_SESSION_ID", 17)),
}};

inline constexpr PredicateSpan session_rules_for(AgentId id) noexcept {
    switch (id) {
        case AgentId::ClaudeCode: return {kSessionRules_ClaudeCode.data(), kSessionRules_ClaudeCode.size()};
        case AgentId::Cursor: return {kSessionRules_Cursor.data(), kSessionRules_Cursor.size()};
        case AgentId::CursorCli: return {kSessionRules_CursorCli.data(), kSessionRules_CursorCli.size()};
        case AgentId::Codex: return {kSessionRules_Codex.data(), kSessionRules_Codex.size()};
        case AgentId::Cline: return {kSessionRules_Cline.data(), kSessionRules_Cline.size()};
        case AgentId::OpenCode: return {kSessionRules_OpenCode.data(), kSessionRules_OpenCode.size()};
        case AgentId::Goose: return {kSessionRules_Goose.data(), kSessionRules_Goose.size()};
        case AgentId::Amp: return {kSessionRules_Amp.data(), kSessionRules_Amp.size()};
        case AgentId::Antigravity: return {kSessionRules_Antigravity.data(), kSessionRules_Antigravity.size()};
        case AgentId::GitHubCopilot: return {kSessionRules_GitHubCopilot.data(), kSessionRules_GitHubCopilot.size()};
        case AgentId::Crush: return {kSessionRules_Crush.data(), kSessionRules_Crush.size()};
        case AgentId::QwenCode: return {kSessionRules_QwenCode.data(), kSessionRules_QwenCode.size()};
        case AgentId::RooCode: return {kSessionRules_RooCode.data(), kSessionRules_RooCode.size()};
        case AgentId::Cowork: return {kSessionRules_Cowork.data(), kSessionRules_Cowork.size()};
        case AgentId::CodeBuddy: return {kSessionRules_CodeBuddy.data(), kSessionRules_CodeBuddy.size()};
        case AgentId::GrokBuild: return {kSessionRules_GrokBuild.data(), kSessionRules_GrokBuild.size()};
        case AgentId::DeepSeekHarness: return {kSessionRules_DeepSeekHarness.data(), kSessionRules_DeepSeekHarness.size()};
        case AgentId::Hermes: return {kSessionRules_Hermes.data(), kSessionRules_Hermes.size()};
        case AgentId::Warp: return {kSessionRules_Warp.data(), kSessionRules_Warp.size()};
        case AgentId::Pi: return {kSessionRules_Pi.data(), kSessionRules_Pi.size()};
        case AgentId::Kiro: return {kSessionRules_Kiro.data(), kSessionRules_Kiro.size()};
        case AgentId::Fx: return {kSessionRules_Fx.data(), kSessionRules_Fx.size()};
        case AgentId::KimiCode: return {kSessionRules_KimiCode.data(), kSessionRules_KimiCode.size()};
        case AgentId::LettaCode: return {kSessionRules_LettaCode.data(), kSessionRules_LettaCode.size()};
        case AgentId::QoderCli: return {kSessionRules_QoderCli.data(), kSessionRules_QoderCli.size()};
        case AgentId::ZCode: return {kSessionRules_ZCode.data(), kSessionRules_ZCode.size()};
        case AgentId::Droid: return {kSessionRules_Droid.data(), kSessionRules_Droid.size()};
        case AgentId::OhMyPi: return {kSessionRules_OhMyPi.data(), kSessionRules_OhMyPi.size()};
        case AgentId::CodeWhale: return {kSessionRules_CodeWhale.data(), kSessionRules_CodeWhale.size()};
        case AgentId::GrokBot: return {kSessionRules_GrokBot.data(), kSessionRules_GrokBot.size()};
        case AgentId::Muse: return {kSessionRules_Muse.data(), kSessionRules_Muse.size()};
        case AgentId::FrontierAgent: return {kSessionRules_FrontierAgent.data(), kSessionRules_FrontierAgent.size()};
        default: return {nullptr, 0};
    }
}

inline constexpr std::array<RuleEntry, 138> kRules = {{
    {EnvPredicate::nonblank(std::string_view("SAND_AGENT", 10)), AgentId::GrokBot},
    {EnvPredicate::nonblank(std::string_view("SAND_BOX_BOOT_ID", 16)), AgentId::GrokBot},
    {EnvPredicate::nonblank(std::string_view("SAND_BOX_STORE_ID", 17)), AgentId::GrokBot},
    {EnvPredicate::all(kPredGroup_0), AgentId::GrokBot},
    {EnvPredicate::nonempty(std::string_view("AMP_CURRENT_THREAD_ID", 21)), AgentId::Amp},
    {EnvPredicate::nonblank(std::string_view("WORKBUDDY_APPLICATION_NAME", 26)), AgentId::WorkBuddy},
    {EnvPredicate::nonblank(std::string_view("WORKBUDDY_APP_NAME", 18)), AgentId::WorkBuddy},
    {EnvPredicate::nonempty(std::string_view("CODEBUDDY", 9)), AgentId::CodeBuddy},
    {EnvPredicate::nonempty(std::string_view("CODEBUDDY_SESSION_ID", 20)), AgentId::CodeBuddy},
    {EnvPredicate::nonempty(std::string_view("CODEBUDDY_PROJECT_DIR", 21)), AgentId::CodeBuddy},
    {EnvPredicate::nonblank(std::string_view("QODER_WORK_INTEGRATION_PRODUCT", 30)), AgentId::QwenWork},
    {EnvPredicate::nonblank(std::string_view("QODERWORK_EXECUTION_ENV", 23)), AgentId::QwenWork},
    {EnvPredicate::nonblank(std::string_view("QODER_CLI", 9)), AgentId::QoderCli},
    {EnvPredicate::nonblank(std::string_view("QODERCN_CLI", 11)), AgentId::QoderCli},
    {EnvPredicate::nonblank(std::string_view("QODER_AGENT", 11)), AgentId::QoderCli},
    {EnvPredicate::nonblank(std::string_view("QODER_PROJECT_DIR", 17)), AgentId::QoderCli},
    {EnvPredicate::nonblank(std::string_view("QODER_PLUGIN_ROOT", 17)), AgentId::QoderCli},
    {EnvPredicate::nonblank(std::string_view("QODER_PLUGIN_DATA", 17)), AgentId::QoderCli},
    {EnvPredicate::nonblank(std::string_view("ZCODE_SESSION_ID", 16)), AgentId::ZCode},
    {EnvPredicate::nonblank(std::string_view("ZCODE_PROJECT_DIR", 17)), AgentId::ZCode},
    {EnvPredicate::nonblank(std::string_view("ZCODE_RUNTIME_ENV", 17)), AgentId::ZCode},
    {EnvPredicate::nonblank(std::string_view("ZCODE_APP_VERSION", 17)), AgentId::ZCode},
    {EnvPredicate::nonblank(std::string_view("DROID_CLI", 9)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("FACTORY_SESSION_ID", 18)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("DROID_PROTECTED_PID", 19)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("FACTORY_PROJECT_DIR", 19)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("DROID_PROJECT_DIR", 17)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("DROID_PLUGIN_ROOT", 17)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("DROID_PLUGIN_DATA", 17)), AgentId::Droid},
    {EnvPredicate::nonblank(std::string_view("MUSE_RELEASE_INFO", 17)), AgentId::MuseCode},
    {EnvPredicate::exact(std::string_view("GROK_AGENT", 10), std::string_view("1", 1)), AgentId::GrokBuild},
    {EnvPredicate::nonblank(std::string_view("GROK_SESSION_ID", 15)), AgentId::GrokBuild},
    {EnvPredicate::exact(std::string_view("OMPCODE", 7), std::string_view("1", 1)), AgentId::OhMyPi},
    {EnvPredicate::nonblank(std::string_view("OMP_BASH_SESSION", 16)), AgentId::OhMyPi},
    {EnvPredicate::nonblank(std::string_view("PI_TOOL_CALL_ID", 15)), AgentId::OhMyPi},
    {EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_IS_COWORK", 21)), AgentId::Cowork},
    {EnvPredicate::exact(std::string_view("CLAUDE_CODE_CHILD_SESSION", 25), std::string_view("1", 1)), AgentId::ClaudeCode},
    {EnvPredicate::nonempty(std::string_view("CLAUDECODE", 10)), AgentId::ClaudeCode},
    {EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_ENTRYPOINT", 22)), AgentId::ClaudeCode},
    {EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_SESSION_ID", 22)), AgentId::ClaudeCode},
    {EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_EXECPATH", 20)), AgentId::ClaudeCode},
    {EnvPredicate::trimmed_exact(std::string_view("CURSOR_EXTENSION_HOST_ROLE", 26), std::string_view("agent-exec", 10)), AgentId::CursorCli},
    {EnvPredicate::nonempty(std::string_view("CURSOR_SANDBOX", 14)), AgentId::CursorCli},
    {EnvPredicate::nonempty(std::string_view("CURSOR_AGENT", 12)), AgentId::Cursor},
    {EnvPredicate::nonempty(std::string_view("QWEN_CODE", 9)), AgentId::QwenCode},
    {EnvPredicate::nonempty(std::string_view("VECLI_SANDBOX", 13)), AgentId::VeCli},
    {EnvPredicate::nonempty(std::string_view("VECLI_DIR", 9)), AgentId::VeCli},
    {EnvPredicate::nonempty(std::string_view("GEMINI_CLI", 10)), AgentId::GeminiCli},
    {EnvPredicate::nonempty(std::string_view("CODEX_THREAD_ID", 15)), AgentId::Codex},
    {EnvPredicate::nonempty(std::string_view("CODEX_SANDBOX", 13)), AgentId::Codex},
    {EnvPredicate::nonempty(std::string_view("CODEX_SANDBOX_NETWORK_DISABLED", 30)), AgentId::Codex},
    {EnvPredicate::nonempty(std::string_view("CODEX_CI", 8)), AgentId::Codex},
    {EnvPredicate::nonblank(std::string_view("CODEX_SESSION_ID", 16)), AgentId::Codex},
    {EnvPredicate::nonempty(std::string_view("ANTIGRAVITY_AGENT", 17)), AgentId::Antigravity},
    {EnvPredicate::nonempty(std::string_view("ANTIGRAVITY_PROJECT_ID", 22)), AgentId::Antigravity},
    {EnvPredicate::nonblank(std::string_view("ANTIGRAVITY_CLI_ALIAS", 21)), AgentId::Antigravity},
    {EnvPredicate::nonempty(std::string_view("AUGMENT_AGENT", 13)), AgentId::Augment},
    {EnvPredicate::nonempty(std::string_view("CLINE_ACTIVE", 12)), AgentId::Cline},
    {EnvPredicate::nonempty(std::string_view("CLINE_TASK_ID", 13)), AgentId::Cline},
    {EnvPredicate::nonempty(std::string_view("ROO_CODE_TASK_ID", 16)), AgentId::RooCode},
    {EnvPredicate::nonblank(std::string_view("ROO_ACTIVE", 10)), AgentId::RooCode},
    {EnvPredicate::nonblank(std::string_view("ROO_CLI_RUNTIME", 15)), AgentId::RooCode},
    {EnvPredicate::nonempty(std::string_view("CRUSH", 5)), AgentId::Crush},
    {EnvPredicate::nonempty(std::string_view("IFLOW_CLI", 9)), AgentId::IflowCli},
    {EnvPredicate::nonempty(std::string_view("OZ_RUN_ID", 9)), AgentId::Warp},
    {EnvPredicate::nonblank(std::string_view("MAVIS_SESSION_TRANSFER_CLIENT", 29)), AgentId::MiniMaxCode},
    {EnvPredicate::nonblank(std::string_view("__MAVIS_MCODE_TOOLS_BROKER_ENDPOINT", 35)), AgentId::MiniMaxCode},
    {EnvPredicate::nonempty(std::string_view("PI_CODING_AGENT", 15)), AgentId::Pi},
    {EnvPredicate::nonblank(std::string_view("PI_SESSION_ID", 13)), AgentId::Pi},
    {EnvPredicate::nonempty(std::string_view("KIRO_AGENT_PATH", 15)), AgentId::Kiro},
    {EnvPredicate::nonblank(std::string_view("KIRO_SESSION_ID", 15)), AgentId::Kiro},
    {EnvPredicate::all(kPredGroup_1), AgentId::Kiro},
    {EnvPredicate::nonempty(std::string_view("FIREBENDER_TERMINAL", 19)), AgentId::Firebender},
    {EnvPredicate::contains(std::string_view("AWS_EXECUTION_ENV", 17), std::string_view("AmazonQ-For-CLI", 15)), AgentId::AmazonQCli},
    {EnvPredicate::contains(std::string_view("PS1", 3), std::string_view("###PS1JSON###", 13)), AgentId::OpenHands},
    {EnvPredicate::contains(std::string_view("PROMPT_COMMAND", 14), std::string_view("###PS1JSON###", 13)), AgentId::OpenHands},
    {EnvPredicate::exact(std::string_view("KILO", 4), std::string_view("1", 1)), AgentId::KiloCode},
    {EnvPredicate::exact(std::string_view("MIMOCODE", 8), std::string_view("1", 1)), AgentId::MimoCode},
    {EnvPredicate::nonblank(std::string_view("MIMOCODE_PID", 12)), AgentId::MimoCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE", 8)), AgentId::OpenCode},
    {EnvPredicate::nonblank(std::string_view("OPENCODE_SESSION_ID", 19)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE_PID", 12)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE_BIN_PATH", 17)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE_SERVER", 15)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE_APP_INFO", 17)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE_MODES", 14)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("OPENCODE_CLIENT", 15)), AgentId::OpenCode},
    {EnvPredicate::nonempty(std::string_view("TRAE_AI_SHELL_ID", 16)), AgentId::Trae},
    {EnvPredicate::nonempty(std::string_view("GOOSE_TERMINAL", 14)), AgentId::Goose},
    {EnvPredicate::nonempty(std::string_view("COPILOT_AGENT_SESSION_ID", 24)), AgentId::GitHubCopilot},
    {EnvPredicate::nonempty(std::string_view("COPILOT_AGENT", 13)), AgentId::GitHubCopilot},
    {EnvPredicate::nonempty(std::string_view("COPILOT_CLI", 11)), AgentId::GitHubCopilot},
    {EnvPredicate::nonempty(std::string_view("COPILOT_AGENT_JOB_ID", 20)), AgentId::GitHubCopilot},
    {EnvPredicate::exact(std::string_view("DSH_SHELL", 9), std::string_view("1", 1)), AgentId::DeepSeekHarness},
    {EnvPredicate::exact(std::string_view("HERMES_AGENT", 12), std::string_view("true", 4)), AgentId::Hermes},
    {EnvPredicate::nonblank(std::string_view("HERMES_SESSION_ID", 17)), AgentId::Hermes},
    {EnvPredicate::exact(std::string_view("OPENCLAW_SHELL", 14), std::string_view("exec", 4)), AgentId::OpenClaw},
    {EnvPredicate::nonblank(std::string_view("JUNIE_SHIM_PATH", 15)), AgentId::Junie},
    {EnvPredicate::exact(std::string_view("VTCODE", 6), std::string_view("1", 1)), AgentId::VTCode},
    {EnvPredicate::nonblank(std::string_view("KIMI_CODE_SESSION_ID", 20)), AgentId::KimiCode},
    {EnvPredicate::exact(std::string_view("VIBE_SESSION", 12), std::string_view("1", 1)), AgentId::MistralVibe},
    {EnvPredicate::nonblank(std::string_view("LETTA_AGENT_ID", 14)), AgentId::LettaCode},
    {EnvPredicate::nonblank(std::string_view("LETTA_CONVERSATION_ID", 21)), AgentId::LettaCode},
    {EnvPredicate::exact(std::string_view("AUTOHAND_CLI", 12), std::string_view("1", 1)), AgentId::Autohand},
    {EnvPredicate::nonblank(std::string_view("FX_SESSION_ID", 13)), AgentId::Fx},
    {EnvPredicate::nonblank(std::string_view("FX_AGENT", 8)), AgentId::Fx},
    {EnvPredicate::nonblank(std::string_view("FX_PARENT_SESSION_ID", 20)), AgentId::Fx},
    {EnvPredicate::nonblank(std::string_view("FX_BIN", 6)), AgentId::Fx},
    {EnvPredicate::exact(std::string_view("DEEPAGENTS_CODE", 15), std::string_view("1", 1)), AgentId::DeepAgents},
    {EnvPredicate::nonblank(std::string_view("FREEHAND_SESSION", 16)), AgentId::Freehand},
    {EnvPredicate::exact(std::string_view("OR_APP_NAME", 11), std::string_view("Aider", 5)), AgentId::Aider},
    {EnvPredicate::nonblank(std::string_view("CODEWHALE_AGENT_PROJECT", 23)), AgentId::CodeWhale},
    {EnvPredicate::nonblank(std::string_view("CODEWHALE_AGENT_POSTURE", 23)), AgentId::CodeWhale},
    {EnvPredicate::nonblank(std::string_view("CODEWHALE_AGENT_THREAD_ID", 25)), AgentId::CodeWhale},
    {EnvPredicate::nonblank(std::string_view("CODEWHALE_AGENT_TOOL_CALL_ID", 28)), AgentId::CodeWhale},
    {EnvPredicate::nonblank(std::string_view("APODEX_SESSION_ID", 17)), AgentId::FrontierAgent},
    {EnvPredicate::nonblank(std::string_view("WINDSURF_CASCADE_TERMINAL", 25)), AgentId::Windsurf},
    {EnvPredicate::nonblank(std::string_view("ASTRBOT_CLI", 11)), AgentId::AstrBot},
    {EnvPredicate::nonblank(std::string_view("JARVIS_IS_ASSIGNED", 18)), AgentId::Muse},
    {EnvPredicate::nonblank(std::string_view("JARVIS_TOOL_CALL_ID", 19)), AgentId::Muse},
    {EnvPredicate::nonblank(std::string_view("JARVIS_HATCHLING_ID", 19)), AgentId::Muse},
    {EnvPredicate::nonblank(std::string_view("HATCH_API_SOCKET", 16)), AgentId::Muse},
    {EnvPredicate::nonblank(std::string_view("MANUS_LONG_DESKTOP_WORKER", 25)), AgentId::Cue},
    {EnvPredicate::nonblank(std::string_view("MANUS_OPERATOR_PLATFORM", 23)), AgentId::Cue},
    {EnvPredicate::nonblank(std::string_view("MANUS_ADDON_RUNTIME_SPEC_PATH", 29)), AgentId::Manus},
    {EnvPredicate::nonblank(std::string_view("MANUS_ADDON_RUNTIME_SPECS_REVISION", 34)), AgentId::Manus},
    {EnvPredicate::nonblank(std::string_view("DOUBAO_OFFICE_AGENT_NAME", 24)), AgentId::DoubaoWork},
    {EnvPredicate::all(kPredGroup_2), AgentId::Cursor},
    {EnvPredicate::nonblank(std::string_view("DEVIN_DIR", 9)), AgentId::Devin},
    {EnvPredicate::nonblank(std::string_view("DEVIN_DISABLE_HISTEXPAND", 24)), AgentId::Devin},
    {EnvPredicate::nonblank(std::string_view("INSTINCT_OUTER_TOOL_USE_ID", 26)), AgentId::Instinct},
    {EnvPredicate::nonblank(std::string_view("INSTINCT_OUTER_TOOL_USE_STARTED_AT", 34)), AgentId::Instinct},
    {EnvPredicate::nonblank(std::string_view("INSTINCT_OUTER_TOOL_USE_TIMEOUT_SECONDS", 39)), AgentId::Instinct},
    {EnvPredicate::nonblank(std::string_view("TODAY_ENV", 9)), AgentId::Today},
    {EnvPredicate::nonblank(std::string_view("GEMINI_WORKSPACE_DIR", 20)), AgentId::GeminiTasks},
    {EnvPredicate::all(kPredGroup_3), AgentId::Jules},
    {EnvPredicate::all(kPredGroup_4), AgentId::Zed},
    {EnvPredicate::all(kPredGroup_5), AgentId::Zed},
}};

inline constexpr std::array<FileSignalEntry, 1> kFileSignals = {{
    {std::string_view("/opt/.devin", 11), AgentId::Devin},
}};

inline constexpr std::array<RefinementEntry, 1> kRefinements = {{
    {AgentId::ClaudeCode, AgentId::Cowork, EnvPredicate::nonempty(std::string_view("CLAUDE_CODE_IS_COWORK", 21))},
}};

inline constexpr std::array<NearMissEntry, 6> kNearMisses = {{
    {EnvPredicate::nonempty(std::string_view("CURSOR_TRACE_ID", 15)), EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("head -n 10000 | cat", 19)), std::string_view("present without legacy Cursor agent PAGER override", 50)},
    {EnvPredicate::nonempty(std::string_view("CURSOR_EXTENSION_HOST_ROLE", 26)), EnvPredicate::trimmed_exact(std::string_view("CURSOR_EXTENSION_HOST_ROLE", 26), std::string_view("agent-exec", 10)), std::string_view("role is not 'agent-exec'", 24)},
    {EnvPredicate::nonempty(std::string_view("AGENT_CONTEXT_OUT", 17)), EnvPredicate::nonempty(std::string_view("AGENT_DISPLAY_OUT", 17)), std::string_view("missing companion AGENT_DISPLAY_OUT FIFO var", 44)},
    {EnvPredicate::nonempty(std::string_view("AGENT_DISPLAY_OUT", 17)), EnvPredicate::nonempty(std::string_view("AGENT_CONTEXT_OUT", 17)), std::string_view("missing companion AGENT_CONTEXT_OUT FIFO var", 44)},
    {EnvPredicate::exact(std::string_view("ZED_TERM", 8), std::string_view("true", 4)), EnvPredicate::all(kPredGroup_6), std::string_view("ambient Zed terminal without ACP agent pager overrides", 54)},
    {EnvPredicate::nonblank(std::string_view("OPENCLAW_SHELL", 14)), EnvPredicate::exact(std::string_view("OPENCLAW_SHELL", 14), std::string_view("exec", 4)), std::string_view("OpenClaw shell mode is not 'exec'", 33)},
}};

inline constexpr std::array<std::string_view, 9> kSharedAmbientVars = {{
    std::string_view("HOME", 4),
    std::string_view("USER", 4),
    std::string_view("TERM_PROGRAM", 12),
    std::string_view("PAGER", 5),
    std::string_view("GIT_PAGER", 9),
    std::string_view("PS1", 3),
    std::string_view("PROMPT_COMMAND", 14),
    std::string_view("AWS_EXECUTION_ENV", 17),
    std::string_view("OR_APP_NAME", 11),
}};

inline constexpr std::array<ScrubRemovalEntry, 6> kScrubConditionalRemovals = {{
    {std::string_view("PS1", 3), EnvPredicate::contains(std::string_view("PS1", 3), std::string_view("###PS1JSON###", 13))},
    {std::string_view("PROMPT_COMMAND", 14), EnvPredicate::contains(std::string_view("PROMPT_COMMAND", 14), std::string_view("###PS1JSON###", 13))},
    {std::string_view("AWS_EXECUTION_ENV", 17), EnvPredicate::contains(std::string_view("AWS_EXECUTION_ENV", 17), std::string_view("AmazonQ-For-CLI", 15))},
    {std::string_view("OR_APP_NAME", 11), EnvPredicate::exact(std::string_view("OR_APP_NAME", 11), std::string_view("Aider", 5))},
    {std::string_view("PAGER", 5), EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("head -n 10000 | cat", 19))},
    {std::string_view("PAGER", 5), EnvPredicate::exact(std::string_view("PAGER", 5), std::string_view("", 0))},
}};

inline constexpr std::array<std::string_view, 157> kDetectionEnvVars = {{
    std::string_view("AI_AGENT", 8),
    std::string_view("AGENT", 5),
    std::string_view("CLAUDE_CODE_IS_COWORK", 21),
    std::string_view("TRACEPARENT", 11),
    std::string_view("SAND_AGENT", 10),
    std::string_view("SAND_BOX_BOOT_ID", 16),
    std::string_view("SAND_BOX_STORE_ID", 17),
    std::string_view("SAND_MANIFEST_V2", 16),
    std::string_view("CURSOR_AGENT", 12),
    std::string_view("SAND_SUPERVISOR_ENABLED", 23),
    std::string_view("AMP_CURRENT_THREAD_ID", 21),
    std::string_view("WORKBUDDY_APPLICATION_NAME", 26),
    std::string_view("WORKBUDDY_APP_NAME", 18),
    std::string_view("CODEBUDDY", 9),
    std::string_view("CODEBUDDY_SESSION_ID", 20),
    std::string_view("CODEBUDDY_PROJECT_DIR", 21),
    std::string_view("QODER_WORK_INTEGRATION_PRODUCT", 30),
    std::string_view("QODERWORK_EXECUTION_ENV", 23),
    std::string_view("QODER_CLI", 9),
    std::string_view("QODERCN_CLI", 11),
    std::string_view("QODER_AGENT", 11),
    std::string_view("QODER_PROJECT_DIR", 17),
    std::string_view("QODER_PLUGIN_ROOT", 17),
    std::string_view("QODER_PLUGIN_DATA", 17),
    std::string_view("ZCODE_SESSION_ID", 16),
    std::string_view("ZCODE_PROJECT_DIR", 17),
    std::string_view("ZCODE_RUNTIME_ENV", 17),
    std::string_view("ZCODE_APP_VERSION", 17),
    std::string_view("DROID_CLI", 9),
    std::string_view("FACTORY_SESSION_ID", 18),
    std::string_view("DROID_PROTECTED_PID", 19),
    std::string_view("FACTORY_PROJECT_DIR", 19),
    std::string_view("DROID_PROJECT_DIR", 17),
    std::string_view("DROID_PLUGIN_ROOT", 17),
    std::string_view("DROID_PLUGIN_DATA", 17),
    std::string_view("MUSE_RELEASE_INFO", 17),
    std::string_view("GROK_AGENT", 10),
    std::string_view("GROK_SESSION_ID", 15),
    std::string_view("OMPCODE", 7),
    std::string_view("OMP_BASH_SESSION", 16),
    std::string_view("PI_TOOL_CALL_ID", 15),
    std::string_view("CLAUDE_CODE_CHILD_SESSION", 25),
    std::string_view("CLAUDECODE", 10),
    std::string_view("CLAUDE_CODE_ENTRYPOINT", 22),
    std::string_view("CLAUDE_CODE_SESSION_ID", 22),
    std::string_view("CLAUDE_CODE_EXECPATH", 20),
    std::string_view("CURSOR_EXTENSION_HOST_ROLE", 26),
    std::string_view("CURSOR_SANDBOX", 14),
    std::string_view("QWEN_CODE", 9),
    std::string_view("VECLI_SANDBOX", 13),
    std::string_view("VECLI_DIR", 9),
    std::string_view("GEMINI_CLI", 10),
    std::string_view("CODEX_THREAD_ID", 15),
    std::string_view("CODEX_SANDBOX", 13),
    std::string_view("CODEX_SANDBOX_NETWORK_DISABLED", 30),
    std::string_view("CODEX_CI", 8),
    std::string_view("CODEX_SESSION_ID", 16),
    std::string_view("ANTIGRAVITY_AGENT", 17),
    std::string_view("ANTIGRAVITY_PROJECT_ID", 22),
    std::string_view("ANTIGRAVITY_CLI_ALIAS", 21),
    std::string_view("AUGMENT_AGENT", 13),
    std::string_view("CLINE_ACTIVE", 12),
    std::string_view("CLINE_TASK_ID", 13),
    std::string_view("ROO_CODE_TASK_ID", 16),
    std::string_view("ROO_ACTIVE", 10),
    std::string_view("ROO_CLI_RUNTIME", 15),
    std::string_view("CRUSH", 5),
    std::string_view("IFLOW_CLI", 9),
    std::string_view("OZ_RUN_ID", 9),
    std::string_view("MAVIS_SESSION_TRANSFER_CLIENT", 29),
    std::string_view("__MAVIS_MCODE_TOOLS_BROKER_ENDPOINT", 35),
    std::string_view("PI_CODING_AGENT", 15),
    std::string_view("PI_SESSION_ID", 13),
    std::string_view("KIRO_AGENT_PATH", 15),
    std::string_view("KIRO_SESSION_ID", 15),
    std::string_view("AGENT_CONTEXT_OUT", 17),
    std::string_view("AGENT_DISPLAY_OUT", 17),
    std::string_view("FIREBENDER_TERMINAL", 19),
    std::string_view("AWS_EXECUTION_ENV", 17),
    std::string_view("PS1", 3),
    std::string_view("PROMPT_COMMAND", 14),
    std::string_view("KILO", 4),
    std::string_view("MIMOCODE", 8),
    std::string_view("MIMOCODE_PID", 12),
    std::string_view("OPENCODE", 8),
    std::string_view("OPENCODE_SESSION_ID", 19),
    std::string_view("OPENCODE_PID", 12),
    std::string_view("OPENCODE_BIN_PATH", 17),
    std::string_view("OPENCODE_SERVER", 15),
    std::string_view("OPENCODE_APP_INFO", 17),
    std::string_view("OPENCODE_MODES", 14),
    std::string_view("OPENCODE_CLIENT", 15),
    std::string_view("TRAE_AI_SHELL_ID", 16),
    std::string_view("GOOSE_TERMINAL", 14),
    std::string_view("COPILOT_AGENT_SESSION_ID", 24),
    std::string_view("COPILOT_AGENT", 13),
    std::string_view("COPILOT_CLI", 11),
    std::string_view("COPILOT_AGENT_JOB_ID", 20),
    std::string_view("DSH_SHELL", 9),
    std::string_view("HERMES_AGENT", 12),
    std::string_view("HERMES_SESSION_ID", 17),
    std::string_view("OPENCLAW_SHELL", 14),
    std::string_view("JUNIE_SHIM_PATH", 15),
    std::string_view("VTCODE", 6),
    std::string_view("KIMI_CODE_SESSION_ID", 20),
    std::string_view("VIBE_SESSION", 12),
    std::string_view("LETTA_AGENT_ID", 14),
    std::string_view("LETTA_CONVERSATION_ID", 21),
    std::string_view("AUTOHAND_CLI", 12),
    std::string_view("FX_SESSION_ID", 13),
    std::string_view("FX_AGENT", 8),
    std::string_view("FX_PARENT_SESSION_ID", 20),
    std::string_view("FX_BIN", 6),
    std::string_view("DEEPAGENTS_CODE", 15),
    std::string_view("FREEHAND_SESSION", 16),
    std::string_view("OR_APP_NAME", 11),
    std::string_view("CODEWHALE_AGENT_PROJECT", 23),
    std::string_view("CODEWHALE_AGENT_POSTURE", 23),
    std::string_view("CODEWHALE_AGENT_THREAD_ID", 25),
    std::string_view("CODEWHALE_AGENT_TOOL_CALL_ID", 28),
    std::string_view("APODEX_SESSION_ID", 17),
    std::string_view("WINDSURF_CASCADE_TERMINAL", 25),
    std::string_view("ASTRBOT_CLI", 11),
    std::string_view("JARVIS_IS_ASSIGNED", 18),
    std::string_view("JARVIS_TOOL_CALL_ID", 19),
    std::string_view("JARVIS_HATCHLING_ID", 19),
    std::string_view("HATCH_API_SOCKET", 16),
    std::string_view("MANUS_LONG_DESKTOP_WORKER", 25),
    std::string_view("MANUS_OPERATOR_PLATFORM", 23),
    std::string_view("MANUS_ADDON_RUNTIME_SPEC_PATH", 29),
    std::string_view("MANUS_ADDON_RUNTIME_SPECS_REVISION", 34),
    std::string_view("DOUBAO_OFFICE_AGENT_NAME", 24),
    std::string_view("CURSOR_TRACE_ID", 15),
    std::string_view("PAGER", 5),
    std::string_view("DEVIN_DIR", 9),
    std::string_view("DEVIN_DISABLE_HISTEXPAND", 24),
    std::string_view("INSTINCT_OUTER_TOOL_USE_ID", 26),
    std::string_view("INSTINCT_OUTER_TOOL_USE_STARTED_AT", 34),
    std::string_view("INSTINCT_OUTER_TOOL_USE_TIMEOUT_SECONDS", 39),
    std::string_view("TODAY_ENV", 9),
    std::string_view("GEMINI_WORKSPACE_DIR", 20),
    std::string_view("USER", 4),
    std::string_view("HOME", 4),
    std::string_view("TERM_PROGRAM", 12),
    std::string_view("GIT_PAGER", 9),
    std::string_view("ZED_TERM", 8),
    std::string_view("CURSOR_CONVERSATION_ID", 22),
    std::string_view("AGENT_SESSION_ID", 16),
    std::string_view("AGENT_THREAD_ID", 15),
    std::string_view("ANTIGRAVITY_TRAJECTORY_ID", 25),
    std::string_view("CRUSH_SESSION_ID", 16),
    std::string_view("QWEN_CODE_SESSION_ID", 20),
    std::string_view("CLAUDE_SESSION_ID", 17),
    std::string_view("DSH_SESSION_ID", 14),
    std::string_view("QODER_SESSION_ID", 16),
    std::string_view("QODERCN_SESSION_ID", 18),
    std::string_view("JARVIS_SESSION_ID", 17),
}};

} // namespace detail

inline constexpr bool has_session_id_support(AgentId id) noexcept {
    return detail::session_rules_for(id).count > 0;
}

} // namespace is_ai_agent
// --- End generated.hpp (inlined) ---

namespace is_ai_agent {

/// Classification of how a signal contributed to a DetectionReport.
enum class SignalKind {
    /// Known agent identity asserted via AI_AGENT or AGENT.
    Generic,
    /// Refinement marker (e.g. CLAUDE_CODE_IS_COWORK refining ClaudeCode to Cowork).
    Refinement,
    /// Tool-specific environment variable or compound rule.
    ToolEnv,
    /// Filesystem marker check (e.g. /opt/.devin).
    File,
    /// Fallback generic signal (AGENT=1, AI_AGENT=true, or unknown AI_AGENT name).
    GenericFallback,
};

inline constexpr std::string_view to_string(SignalKind kind) noexcept {
    switch (kind) {
        case SignalKind::Generic: return std::string_view("generic", 7);
        case SignalKind::Refinement: return std::string_view("refinement", 10);
        case SignalKind::ToolEnv: return std::string_view("tool_env", 8);
        case SignalKind::File: return std::string_view("file", 4);
        case SignalKind::GenericFallback: return std::string_view("generic_fallback", 16);
    }
    return std::string_view("unknown", 7);
}

/// Environment variable signal that triggered detection.
struct EnvVarSignal {
    std::string_view name;
    std::string value;

    bool operator==(const EnvVarSignal& other) const noexcept {
        return name == other.name && value == other.value;
    }
    bool operator!=(const EnvVarSignal& other) const noexcept {
        return !(*this == other);
    }
};

/// Filesystem marker signal that triggered detection.
struct FileSignal {
    std::string_view path;

    bool operator==(const FileSignal& other) const noexcept {
        return path == other.path;
    }
    bool operator!=(const FileSignal& other) const noexcept {
        return !(*this == other);
    }
};

/// What signal triggered the detection.
using Signal = std::variant<EnvVarSignal, FileSignal>;

/// Format a Signal for human-readable diagnostics (e.g. "env CLAUDECODE=1" or "file /opt/.devin").
inline std::string describe_signal(const Signal& signal) {
    if (const auto* env = std::get_if<EnvVarSignal>(&signal)) {
        std::string out;
        out.reserve(5 + env->name.size() + env->value.size());
        out.append("env ");
        out.append(env->name);
        out.push_back('=');
        out.append(env->value);
        return out;
    }
    const auto& file = std::get<FileSignal>(signal);
    std::string out;
    out.reserve(5 + file.path.size());
    out.append("file ");
    out.append(file.path);
    return out;
}

namespace detail {

inline constexpr bool is_ascii_whitespace(char c) noexcept {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
}

inline constexpr std::string_view trim_ascii(std::string_view s) noexcept {
    std::size_t start = 0;
    while (start < s.size() && is_ascii_whitespace(s[start])) {
        ++start;
    }
    std::size_t end = s.size();
    while (end > start && is_ascii_whitespace(s[end - 1])) {
        --end;
    }
    return s.substr(start, end - start);
}

inline constexpr char ascii_to_lower(char c) noexcept {
    return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : c;
}

inline constexpr bool is_ascii_digit(char c) noexcept {
    return c >= '0' && c <= '9';
}

inline constexpr bool eq_ignore_ascii_case(std::string_view a, std::string_view b) noexcept {
    if (a.size() != b.size()) {
        return false;
    }
    for (std::size_t i = 0; i < a.size(); ++i) {
        if (ascii_to_lower(a[i]) != ascii_to_lower(b[i])) {
            return false;
        }
    }
    return true;
}

inline std::string to_ascii_lowercase(std::string_view s) {
    std::string out;
    out.reserve(s.size());
    for (char c : s) {
        out.push_back(ascii_to_lower(c));
    }
    return out;
}

inline AgentId classify_agent_value(std::string_view value) {
    const std::string lower = to_ascii_lowercase(trim_ascii(value));
    const std::string_view key(lower);
    const auto it = std::lower_bound(
        kAliasTable.begin(),
        kAliasTable.end(),
        key,
        [](const AliasEntry& entry, std::string_view target) noexcept {
            return entry.alias < target;
        }
    );
    if (it != kAliasTable.end() && it->alias == key) {
        return it->agent;
    }
    return AgentId::Unknown;
}

inline AgentId classify_generic_value(std::string_view value) {
    const std::string_view trimmed = trim_ascii(value);
    const AgentId whole = classify_agent_value(trimmed);
    if (is_known(whole)) {
        return whole;
    }

    std::string_view base = trimmed;
    const std::size_t at_pos = trimmed.find('@');
    if (at_pos != std::string_view::npos) {
        const std::string_view head = trimmed.substr(0, at_pos);
        const AgentId by_at = classify_agent_value(head);
        if (is_known(by_at)) {
            return by_at;
        }
        base = head;
    }

    for (std::size_t i = 0; i + 1 < base.size(); ++i) {
        if (base[i] == '_' && is_ascii_digit(base[i + 1])) {
            return classify_agent_value(base.substr(0, i));
        }
    }

    return AgentId::Unknown;
}

inline bool is_falsy(std::string_view value) noexcept {
    const std::string_view trimmed = trim_ascii(value);
    for (const std::string_view falsy : kFalsyValues) {
        if (eq_ignore_ascii_case(trimmed, falsy)) {
            return true;
        }
    }
    return false;
}

inline bool is_truthy(std::string_view value) noexcept {
    const std::string_view trimmed = trim_ascii(value);
    for (const std::string_view truthy : kTruthyValues) {
        if (eq_ignore_ascii_case(trimmed, truthy)) {
            return true;
        }
    }
    return false;
}

inline std::optional<std::string> nonempty(std::optional<std::string> v) {
    if (v && !v->empty()) {
        return v;
    }
    return std::nullopt;
}

inline std::optional<std::string> nonblank(std::optional<std::string> v) {
    if (v && !trim_ascii(*v).empty()) {
        return v;
    }
    return std::nullopt;
}

inline std::optional<std::string> generic_value(std::optional<std::string> v) {
    auto nb = nonblank(std::move(v));
    if (nb && !is_falsy(*nb)) {
        return nb;
    }
    return std::nullopt;
}

struct ParsedTraceParent {
    std::string_view trace_id;
    std::string_view parent_id;
    std::uint8_t flags;
};

inline constexpr bool is_lower_hex_char(char c) noexcept {
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
}

inline constexpr bool is_lower_hex(std::string_view value, std::size_t expected_len) noexcept {
    if (value.size() != expected_len) {
        return false;
    }
    for (char c : value) {
        if (!is_lower_hex_char(c)) {
            return false;
        }
    }
    return true;
}

inline constexpr bool has_nonzero_char(std::string_view value) noexcept {
    for (char c : value) {
        if (c != '0') {
            return true;
        }
    }
    return false;
}

inline constexpr std::uint8_t hex_nibble(char c) noexcept {
    return (c >= '0' && c <= '9') ? static_cast<std::uint8_t>(c - '0')
                                  : static_cast<std::uint8_t>(c - 'a' + 10);
}

inline std::optional<ParsedTraceParent> parse_traceparent(std::string_view raw) noexcept {
    const std::size_t p1 = raw.find('-');
    if (p1 == std::string_view::npos) {
        return std::nullopt;
    }
    const std::size_t p2 = raw.find('-', p1 + 1);
    if (p2 == std::string_view::npos) {
        return std::nullopt;
    }
    const std::size_t p3 = raw.find('-', p2 + 1);
    if (p3 == std::string_view::npos) {
        return std::nullopt;
    }
    const std::size_t p4 = raw.find('-', p3 + 1);

    const std::string_view version = raw.substr(0, p1);
    const std::string_view trace_id = raw.substr(p1 + 1, p2 - p1 - 1);
    const std::string_view parent_id = raw.substr(p2 + 1, p3 - p2 - 1);
    const bool has_extra = (p4 != std::string_view::npos);
    const std::string_view flags_str =
        has_extra ? raw.substr(p3 + 1, p4 - p3 - 1) : raw.substr(p3 + 1);

    if (version == std::string_view("00", 2) && has_extra) {
        return std::nullopt;
    }
    const bool valid =
        is_lower_hex(version, 2) &&
        version != std::string_view("ff", 2) &&
        is_lower_hex(trace_id, 32) &&
        has_nonzero_char(trace_id) &&
        is_lower_hex(parent_id, 16) &&
        has_nonzero_char(parent_id) &&
        is_lower_hex(flags_str, 2);
    if (!valid) {
        return std::nullopt;
    }

    const std::uint8_t flags = static_cast<std::uint8_t>(
        (static_cast<unsigned>(hex_nibble(flags_str[0])) << 4u) |
        static_cast<unsigned>(hex_nibble(flags_str[1]))
    );
    return ParsedTraceParent{trace_id, parent_id, flags};
}

template <typename EnvFn>
inline std::optional<std::pair<std::string_view, std::string>> read_predicate(
    const EnvPredicate& pred,
    const EnvFn& env
) {
    switch (pred.op) {
        case PredicateOp::Nonempty: {
            auto val = nonempty(env(pred.var));
            if (val) {
                return std::make_pair(pred.var, std::move(*val));
            }
            return std::nullopt;
        }
        case PredicateOp::Nonblank: {
            auto val = nonblank(env(pred.var));
            if (val) {
                return std::make_pair(pred.var, std::move(*val));
            }
            return std::nullopt;
        }
        case PredicateOp::Exact: {
            auto val = env(pred.var);
            if (val && *val == pred.value) {
                return std::make_pair(pred.var, std::move(*val));
            }
            return std::nullopt;
        }
        case PredicateOp::TrimmedExact: {
            auto val = nonempty(env(pred.var));
            if (val && trim_ascii(*val) == pred.value) {
                return std::make_pair(pred.var, std::move(*val));
            }
            return std::nullopt;
        }
        case PredicateOp::Contains: {
            auto val = nonempty(env(pred.var));
            if (val && val->find(pred.value) != std::string::npos) {
                return std::make_pair(pred.var, std::move(*val));
            }
            return std::nullopt;
        }
        case PredicateOp::All: {
            if (pred.children == nullptr || pred.child_count == 0) {
                return std::nullopt;
            }
            auto first = read_predicate(pred.children[0], env);
            if (!first) {
                return std::nullopt;
            }
            for (std::size_t i = 1; i < pred.child_count; ++i) {
                if (!read_predicate(pred.children[i], env)) {
                    return std::nullopt;
                }
            }
            return first;
        }
    }
    return std::nullopt;
}

template <typename EnvFn>
inline bool matches_predicate(const EnvPredicate& pred, const EnvFn& env) {
    return read_predicate(pred, env).has_value();
}

template <typename EnvFn>
inline std::pair<AgentId, std::optional<std::pair<std::string_view, std::string>>> refine_agent(
    AgentId id,
    const EnvFn& env
) {
    for (const RefinementEntry& ref : kRefinements) {
        if (id == ref.from) {
            auto matched = read_predicate(ref.predicate, env);
            if (matched) {
                return std::make_pair(ref.to, std::move(matched));
            }
        }
    }
    return std::make_pair(id, std::nullopt);
}

template <typename EnvFn>
inline std::optional<std::string> session_id_for(AgentId id, const EnvFn& env) {
    const PredicateSpan rules = session_rules_for(id);
    for (std::size_t i = 0; i < rules.count; ++i) {
        auto matched = read_predicate(rules.data[i], env);
        if (matched) {
            return std::move(matched->second);
        }
    }
    return std::nullopt;
}

inline bool is_shared_ambient_var(std::string_view var) noexcept {
    for (const std::string_view ambient : kSharedAmbientVars) {
        if (var == ambient) {
            return true;
        }
    }
    return false;
}

inline std::optional<std::string> process_env_lookup(std::string_view name) {
    const std::string key(name);
#if defined(_WIN32)
    char* buf = nullptr;
    std::size_t len = 0;
    if (_dupenv_s(&buf, &len, key.c_str()) != 0 || buf == nullptr) {
        return std::nullopt;
    }
    struct FreeGuard {
        char* ptr;
        ~FreeGuard() { std::free(ptr); }
    } guard{buf};
    return std::string(buf);
#else
    const char* raw = std::getenv(key.c_str());
    if (raw == nullptr) {
        return std::nullopt;
    }
    return std::string(raw);
#endif
}

inline bool process_file_exists(std::string_view path) noexcept {
#ifdef IS_AI_AGENT_NO_FILESYSTEM
    (void)path;
    return false;
#else
    std::error_code ec;
    return std::filesystem::exists(std::filesystem::path(path), ec) && !ec;
#endif
}

template <typename Map>
inline Map scrub_env_impl(const Map& env) {
    Map out = env;
    for (const std::string_view var : kDetectionEnvVars) {
        if (!is_shared_ambient_var(var)) {
            out.erase(std::string(var));
        }
    }
    const auto lookup = [&env](std::string_view name) -> std::optional<std::string> {
        const auto it = env.find(std::string(name));
        if (it == env.end()) {
            return std::nullopt;
        }
        return it->second;
    };
    for (const ScrubRemovalEntry& cond : kScrubConditionalRemovals) {
        if (matches_predicate(cond.predicate, lookup)) {
            out.erase(std::string(cond.var));
        }
    }
    return out;
}

} // namespace detail

/// Parses a canonical slug, known alias, or "unknown" (case-insensitive,
/// trimmed) into an AgentId.
inline std::optional<AgentId> parse_agent_id(std::string_view s) {
    const std::string_view trimmed = detail::trim_ascii(s);
    if (detail::eq_ignore_ascii_case(trimmed, std::string_view("unknown", 7))) {
        return AgentId::Unknown;
    }
    const AgentId id = detail::classify_agent_value(trimmed);
    if (is_known(id)) {
        return id;
    }
    return std::nullopt;
}

/// Classifies a generic AI_AGENT / AGENT-style value (including @version and
/// _<digit>... suffixes), returning the AgentId when it names a known agent
/// and std::nullopt otherwise.
inline std::optional<AgentId> agent_id_from_generic_env(std::string_view value) {
    const AgentId id = detail::classify_generic_value(value);
    if (is_known(id)) {
        return id;
    }
    return std::nullopt;
}

/// A detected AI agent and the signal that revealed it.
struct Agent {
    AgentId id;
    std::string_view name;
    Signal signal;
    std::optional<std::string> session_id;
    std::optional<std::string> traceparent;

    constexpr bool is_known() const noexcept {
        return ::is_ai_agent::is_known(id);
    }

    constexpr bool is(AgentId other) const noexcept {
        return id == other;
    }

    std::optional<std::string> scoped_session_id() const {
        if (!session_id) {
            return std::nullopt;
        }
        const std::string_view slug = to_string(id);
        std::string out;
        out.reserve(slug.size() + 1 + session_id->size());
        out.append(slug);
        out.push_back(':');
        out.append(*session_id);
        return out;
    }

    std::optional<std::string_view> trace_id() const noexcept {
        if (!traceparent) {
            return std::nullopt;
        }
        const auto parsed = detail::parse_traceparent(*traceparent);
        if (!parsed) {
            return std::nullopt;
        }
        return parsed->trace_id;
    }

    std::optional<std::string_view> parent_id() const noexcept {
        if (!traceparent) {
            return std::nullopt;
        }
        const auto parsed = detail::parse_traceparent(*traceparent);
        if (!parsed) {
            return std::nullopt;
        }
        return parsed->parent_id;
    }

    std::optional<bool> trace_sampled() const noexcept {
        if (!traceparent) {
            return std::nullopt;
        }
        const auto parsed = detail::parse_traceparent(*traceparent);
        if (!parsed) {
            return std::nullopt;
        }
        return (parsed->flags & 0x01u) != 0;
    }

    bool operator==(const Agent& other) const noexcept {
        return id == other.id &&
               name == other.name &&
               signal == other.signal &&
               session_id == other.session_id &&
               traceparent == other.traceparent;
    }

    bool operator!=(const Agent& other) const noexcept {
        return !(*this == other);
    }
};

/// A single matching signal captured during explain().
struct MatchedSignal {
    AgentId agent;
    Signal signal;
    SignalKind kind;

    bool operator==(const MatchedSignal& other) const noexcept {
        return agent == other.agent && signal == other.signal && kind == other.kind;
    }
    bool operator!=(const MatchedSignal& other) const noexcept {
        return !(*this == other);
    }
};

/// A notable environment variable that was inspected and intentionally ignored.
struct IgnoredSignal {
    std::string_view name;
    std::string value;
    std::string_view reason;

    bool operator==(const IgnoredSignal& other) const noexcept {
        return name == other.name && value == other.value && reason == other.reason;
    }
    bool operator!=(const IgnoredSignal& other) const noexcept {
        return !(*this == other);
    }
};

/// Full diagnostic output from explain().
struct DetectionReport {
    std::optional<Agent> primary;
    std::vector<Agent> matches;
    std::vector<MatchedSignal> signals;
    std::vector<IgnoredSignal> ignored;

    bool operator==(const DetectionReport& other) const noexcept {
        return primary == other.primary &&
               matches == other.matches &&
               signals == other.signals &&
               ignored == other.ignored;
    }
    bool operator!=(const DetectionReport& other) const noexcept {
        return !(*this == other);
    }
};

namespace detail {

template <typename EnvFn>
inline Agent build_agent(AgentId id, Signal signal, const EnvFn& env) {
    const auto refined = refine_agent(id, env);
    const AgentId final_id = refined.first;
    return Agent{
        final_id,
        agent_name(final_id),
        std::move(signal),
        session_id_for(final_id, env),
        nonblank(env(kTraceparentVar)),
    };
}

} // namespace detail

/// Configurable detector for live processes, captured environment maps, or
/// sandboxed environments without filesystem access.
class Detector {
public:
    using EnvLookup = std::function<std::optional<std::string>(std::string_view)>;
    using FileExists = std::function<bool(std::string_view)>;

    /// Creates a detector inspecting the live process environment and filesystem
    /// (filesystem checks return false when IS_AI_AGENT_NO_FILESYSTEM is defined).
    static Detector process() {
        return Detector(
            [](std::string_view name) { return detail::process_env_lookup(name); },
            [](std::string_view path) { return detail::process_file_exists(path); }
        );
    }

    /// Creates a detector backed by a copy of an ordered environment map with
    /// filesystem checks disabled.
    static Detector from_env(const std::map<std::string, std::string>& env) {
        return from_env([env](std::string_view name) -> std::optional<std::string> {
            const auto it = env.find(std::string(name));
            if (it == env.end()) {
                return std::nullopt;
            }
            return it->second;
        });
    }

    /// Creates a detector backed by a copy of an unordered environment map with
    /// filesystem checks disabled.
    static Detector from_env(const std::unordered_map<std::string, std::string>& env) {
        return from_env([env](std::string_view name) -> std::optional<std::string> {
            const auto it = env.find(std::string(name));
            if (it == env.end()) {
                return std::nullopt;
            }
            return it->second;
        });
    }

    /// Creates a detector backed by a custom lookup callable with filesystem
    /// checks disabled.
    static Detector from_env(EnvLookup lookup) {
        return Detector(std::move(lookup), [](std::string_view) noexcept { return false; });
    }

    /// Returns a copy of this detector with filesystem checks disabled.
    Detector no_filesystem() const {
        return Detector(env_, [](std::string_view) noexcept { return false; });
    }

    /// Returns a copy of this detector using a custom filesystem existence predicate.
    Detector with_file_exists(FileExists file_exists) const {
        return Detector(env_, std::move(file_exists));
    }

    /// Returns true if any AI agent signal is present.
    bool is_ai_agent() const {
        for (const std::string_view var : detail::kGenericVars) {
            auto value = detail::generic_value(env_(var));
            if (value) {
                const AgentId id = detail::classify_generic_value(*value);
                if (is_known(id) ||
                    var == std::string_view("AI_AGENT", 8) ||
                    detail::is_truthy(*value)) {
                    return true;
                }
            }
        }
        for (const detail::RuleEntry& rule : detail::kRules) {
            if (detail::matches_predicate(rule.predicate, env_)) {
                return true;
            }
        }
        for (const detail::FileSignalEntry& fs : detail::kFileSignals) {
            if (file_exists_(fs.path)) {
                return true;
            }
        }
        return false;
    }

    /// Detects the primary AI agent, if any.
    std::optional<Agent> detect() const {
        std::optional<Agent> generic_fallback;
        for (const std::string_view var : detail::kGenericVars) {
            auto value = detail::generic_value(env_(var));
            if (value) {
                const AgentId id = detail::classify_generic_value(*value);
                if (!is_known(id) &&
                    var == std::string_view("AGENT", 5) &&
                    !detail::is_truthy(*value)) {
                    continue;
                }
                Agent agent = detail::build_agent(
                    id,
                    Signal{EnvVarSignal{var, std::move(*value)}},
                    env_
                );
                if (is_known(id)) {
                    return agent;
                }
                if (!generic_fallback) {
                    generic_fallback = std::move(agent);
                }
            }
        }

        for (const detail::RuleEntry& rule : detail::kRules) {
            auto matched = detail::read_predicate(rule.predicate, env_);
            if (matched) {
                return detail::build_agent(
                    rule.agent,
                    Signal{EnvVarSignal{matched->first, std::move(matched->second)}},
                    env_
                );
            }
        }

        for (const detail::FileSignalEntry& fs : detail::kFileSignals) {
            if (file_exists_(fs.path)) {
                return detail::build_agent(
                    fs.agent,
                    Signal{FileSignal{fs.path}},
                    env_
                );
            }
        }

        return generic_fallback;
    }

    /// Detects all distinct AI agents present, in priority order.
    std::vector<Agent> detect_all() const {
        return explain().matches;
    }

    /// Runs full diagnostic detection, including secondary signals and ignored
    /// near-miss environment variables.
    DetectionReport explain() const {
        DetectionReport report;
        std::vector<std::pair<Agent, MatchedSignal>> fallbacks;

        const auto push_agent = [&](AgentId id, Signal signal, SignalKind kind) {
            auto refined = detail::refine_agent(id, env_);
            const AgentId refined_id = refined.first;
            Agent agent{
                refined_id,
                agent_name(refined_id),
                signal,
                detail::session_id_for(refined_id, env_),
                detail::nonblank(env_(detail::kTraceparentVar)),
            };
            report.signals.push_back(MatchedSignal{id, std::move(signal), kind});
            if (refined.second) {
                report.signals.push_back(MatchedSignal{
                    refined_id,
                    Signal{EnvVarSignal{refined.second->first, std::move(refined.second->second)}},
                    SignalKind::Refinement,
                });
            }
            const bool already_present = std::any_of(
                report.matches.begin(),
                report.matches.end(),
                [refined_id](const Agent& existing) noexcept { return existing.id == refined_id; }
            );
            if (!already_present) {
                report.matches.push_back(std::move(agent));
            }
        };

        // 1. Generic AI_AGENT / AGENT
        for (const std::string_view var : detail::kGenericVars) {
            auto raw = env_(var);
            if (!raw) {
                continue;
            }
            if (detail::trim_ascii(*raw).empty()) {
                report.ignored.push_back(IgnoredSignal{
                    var,
                    std::move(*raw),
                    std::string_view("blank generic value", 19),
                });
                continue;
            }
            if (detail::is_falsy(*raw)) {
                report.ignored.push_back(IgnoredSignal{
                    var,
                    std::move(*raw),
                    std::string_view("explicitly falsy generic value", 30),
                });
                continue;
            }
            const AgentId id = detail::classify_generic_value(*raw);
            if (is_known(id)) {
                push_agent(id, Signal{EnvVarSignal{var, std::move(*raw)}}, SignalKind::Generic);
            } else if (var == std::string_view("AGENT", 5) && !detail::is_truthy(*raw)) {
                report.ignored.push_back(IgnoredSignal{
                    var,
                    std::move(*raw),
                    std::string_view("unrecognized legacy AGENT value", 31),
                });
            } else {
                Signal sig{EnvVarSignal{var, std::move(*raw)}};
                Agent agent = detail::build_agent(AgentId::Unknown, sig, env_);
                MatchedSignal matched{
                    AgentId::Unknown,
                    std::move(sig),
                    SignalKind::GenericFallback,
                };
                fallbacks.emplace_back(std::move(agent), std::move(matched));
            }
        }

        // 2. Unified declarative RULES
        for (const detail::RuleEntry& rule : detail::kRules) {
            auto matched = detail::read_predicate(rule.predicate, env_);
            if (matched) {
                push_agent(
                    rule.agent,
                    Signal{EnvVarSignal{matched->first, std::move(matched->second)}},
                    SignalKind::ToolEnv
                );
            }
        }

        // 3. Filesystem markers
        for (const detail::FileSignalEntry& fs : detail::kFileSignals) {
            if (file_exists_(fs.path)) {
                push_agent(fs.agent, Signal{FileSignal{fs.path}}, SignalKind::File);
            }
        }

        // 4. Generic fallbacks (only become primary when no specific rule matched)
        for (auto& entry : fallbacks) {
            report.signals.push_back(std::move(entry.second));
            if (report.matches.empty()) {
                report.matches.push_back(std::move(entry.first));
            }
        }

        // 5. Near-miss diagnostics for guarded / compound rules
        for (const detail::NearMissEntry& nm : detail::kNearMisses) {
            auto matched = detail::read_predicate(nm.when, env_);
            if (matched && !detail::matches_predicate(nm.unless, env_)) {
                report.ignored.push_back(IgnoredSignal{
                    matched->first,
                    std::move(matched->second),
                    nm.reason,
                });
            }
        }

        if (!report.matches.empty()) {
            report.primary = report.matches.front();
        }
        return report;
    }

private:
    Detector(EnvLookup env, FileExists file_exists)
        : env_(std::move(env)), file_exists_(std::move(file_exists)) {}

    EnvLookup env_;
    FileExists file_exists_;
};

/// Returns true if any AI agent signal is present in the live process.
inline bool is_ai_agent() {
    return Detector::process().is_ai_agent();
}

/// Detects the primary AI agent in the live process, if any.
inline std::optional<Agent> detect() {
    return Detector::process().detect();
}

/// Detects all distinct AI agents present in the live process, in priority order.
inline std::vector<Agent> detect_all() {
    return Detector::process().detect_all();
}

/// Runs full diagnostic detection on the live process.
inline DetectionReport explain() {
    return Detector::process().explain();
}

/// Returns all environment variable names consulted during detection, in exact
/// canonical order.
inline std::vector<std::string_view> detection_env_vars() {
    return std::vector<std::string_view>(
        detail::kDetectionEnvVars.begin(),
        detail::kDetectionEnvVars.end()
    );
}

/// Returns a copy of env with AI agent detection and session environment
/// variables removed while preserving standard shell variables.
inline std::map<std::string, std::string> scrub_env(
    const std::map<std::string, std::string>& env
) {
    return detail::scrub_env_impl(env);
}

/// Unordered-map overload of scrub_env.
inline std::unordered_map<std::string, std::string> scrub_env(
    const std::unordered_map<std::string, std::string>& env
) {
    return detail::scrub_env_impl(env);
}

/// Scrubs inherited AI agent markers from env and sets AI_AGENT to id's
/// canonical slug.
inline std::map<std::string, std::string> impersonate_env(
    const std::map<std::string, std::string>& env,
    AgentId id
) {
    auto out = scrub_env(env);
    out[std::string(detail::kGenericVars[0])] = std::string(to_string(id));
    return out;
}

/// Unordered-map overload of impersonate_env.
inline std::unordered_map<std::string, std::string> impersonate_env(
    const std::unordered_map<std::string, std::string>& env,
    AgentId id
) {
    auto out = scrub_env(env);
    out[std::string(detail::kGenericVars[0])] = std::string(to_string(id));
    return out;
}

} // namespace is_ai_agent

#endif // IS_AI_AGENT_IS_AI_AGENT_HPP
