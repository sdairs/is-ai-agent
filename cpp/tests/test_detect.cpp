// Comprehensive zero-dependency C++17 unit tests for is_ai_agent.
// Compiles cleanly against both multi-header and single-header builds,
// with and without IS_AI_AGENT_NO_FILESYSTEM.

#ifdef IS_AI_AGENT_USE_SINGLE_HEADER
#include "is_ai_agent.hpp"
#else
#include "is_ai_agent/is_ai_agent.hpp"
#endif

#include <cstdlib>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

namespace {

int g_passed = 0;
int g_failed = 0;

void check_impl(bool cond, const char* expr, int line) {
    if (cond) {
        ++g_passed;
    } else {
        ++g_failed;
        std::cerr << "FAIL at line " << line << ": " << expr << "\n";
    }
}

#define CHECK(expr) check_impl(static_cast<bool>(expr), #expr, __LINE__)

using EnvMap = std::map<std::string, std::string>;
using UEnvMap = std::unordered_map<std::string, std::string>;

void test_agent_metadata_and_roundtrip() {
    const auto& all = is_ai_agent::all_agent_ids();
    CHECK(all.size() == 79);
    CHECK(!is_ai_agent::is_known(is_ai_agent::AgentId::Unknown));
    CHECK(is_ai_agent::to_string(is_ai_agent::AgentId::Unknown) == "unknown");
    CHECK(is_ai_agent::agent_name(is_ai_agent::AgentId::Unknown) == "AI agent");
    CHECK(is_ai_agent::agent_aliases(is_ai_agent::AgentId::Unknown).empty());
    CHECK(!is_ai_agent::has_session_id_support(is_ai_agent::AgentId::Unknown));

    std::set<std::string_view> seen_slugs;
    for (const auto id : all) {
        CHECK(is_ai_agent::is_known(id));
        const std::string_view slug = is_ai_agent::to_string(id);
        CHECK(!slug.empty());
        CHECK(seen_slugs.insert(slug).second);
        CHECK(!is_ai_agent::agent_name(id).empty());

        const auto aliases = is_ai_agent::agent_aliases(id);
        CHECK(!aliases.empty());
        CHECK(aliases.front() == slug);

        // Canonical slug round-trips through parse_agent_id & agent_id_from_generic_env
        CHECK(is_ai_agent::parse_agent_id(slug) == id);
        CHECK(is_ai_agent::agent_id_from_generic_env(slug) == id);

        for (const auto alias : aliases) {
            CHECK(is_ai_agent::parse_agent_id(alias) == id);
            CHECK(is_ai_agent::agent_id_from_generic_env(alias) == id);
        }
    }

    CHECK(is_ai_agent::parse_agent_id("  UNKNOWN  ") == is_ai_agent::AgentId::Unknown);
    CHECK(!is_ai_agent::parse_agent_id("claude-code@1.0").has_value());
    CHECK(!is_ai_agent::parse_agent_id("does-not-exist").has_value());

    CHECK(!is_ai_agent::agent_id_from_generic_env("unknown").has_value());
    CHECK(!is_ai_agent::agent_id_from_generic_env("0").has_value());
    CHECK(!is_ai_agent::agent_id_from_generic_env("   ").has_value());
    CHECK(is_ai_agent::agent_id_from_generic_env("claude-code_2-1-201_agent") ==
          is_ai_agent::AgentId::ClaudeCode);
    CHECK(is_ai_agent::agent_id_from_generic_env("v0@1.2.3") == is_ai_agent::AgentId::V0);
    CHECK(is_ai_agent::agent_id_from_generic_env("github_copilot_vscode_agent@1.2.3") ==
          is_ai_agent::AgentId::GitHubCopilot);
    CHECK(!is_ai_agent::agent_id_from_generic_env("pi_worker_1").has_value());
    CHECK(!is_ai_agent::agent_id_from_generic_env("grok_build").has_value());
}

void test_empty_and_generic_detection() {
    const auto empty = is_ai_agent::Detector::from_env(EnvMap{});
    CHECK(!empty.is_ai_agent());
    CHECK(!empty.detect().has_value());
    CHECK(empty.detect_all().empty());
    const auto rep = empty.explain();
    CHECK(!rep.primary.has_value());
    CHECK(rep.matches.empty());
    CHECK(rep.signals.empty());
    CHECK(rep.ignored.empty());

    // Blank & falsy generic values ignored, don't suppress tool markers
    const auto blank_falsy = is_ai_agent::Detector::from_env(EnvMap{
        {"AI_AGENT", "   \t\r\n "},
        {"AGENT", "FALSE"},
        {"CLAUDECODE", "1"},
    });
    CHECK(blank_falsy.is_ai_agent());
    const auto r = blank_falsy.explain();
    CHECK(r.primary.has_value());
    CHECK(r.primary->is(is_ai_agent::AgentId::ClaudeCode));
    CHECK(r.ignored.size() == 2);
    CHECK(r.ignored[0].name == "AI_AGENT");
    CHECK(r.ignored[0].reason == "blank generic value");
    CHECK(r.ignored[1].name == "AGENT");
    CHECK(r.ignored[1].reason == "explicitly falsy generic value");

    // Dual fallbacks: AI_AGENT unknown + AGENT=1
    const auto dual = is_ai_agent::Detector::from_env(EnvMap{
        {"AI_AGENT", "custom-bot"},
        {"AGENT", "1"},
    });
    const auto dual_rep = dual.explain();
    CHECK(dual_rep.primary.has_value());
    CHECK(dual_rep.primary->id == is_ai_agent::AgentId::Unknown);
    CHECK(!dual_rep.primary->is_known());
    CHECK(dual_rep.matches.size() == 1);
    CHECK(dual_rep.signals.size() == 2);
    CHECK(dual_rep.signals[0].kind == is_ai_agent::SignalKind::GenericFallback);
    CHECK(dual_rep.signals[1].kind == is_ai_agent::SignalKind::GenericFallback);
    const auto* env_sig = std::get_if<is_ai_agent::EnvVarSignal>(&dual_rep.primary->signal);
    CHECK(env_sig != nullptr);
    CHECK(env_sig->name == "AI_AGENT");
    CHECK(env_sig->value == "custom-bot");
    CHECK(is_ai_agent::describe_signal(dual_rep.primary->signal) == "env AI_AGENT=custom-bot");

    // Unrecognized legacy AGENT ignored
    const auto legacy_unk = is_ai_agent::Detector::from_env(EnvMap{{"AGENT", "custom-script"}});
    CHECK(!legacy_unk.is_ai_agent());
    CHECK(!legacy_unk.detect().has_value());
    const auto legacy_rep = legacy_unk.explain();
    CHECK(legacy_rep.ignored.size() == 1);
    CHECK(legacy_rep.ignored[0].reason == "unrecognized legacy AGENT value");
}

void test_cowork_refinement_and_precedence() {
    // Cowork refines ClaudeCode
    const auto cowork = is_ai_agent::Detector::from_env(EnvMap{
        {"AI_AGENT", "claude-code_2-1-201_agent"},
        {"CLAUDECODE", "1"},
        {"CLAUDE_CODE_SESSION_ID", "sess-1"},
        {"CLAUDE_CODE_IS_COWORK", "1"},
    });
    const auto rep = cowork.explain();
    CHECK(rep.primary.has_value());
    CHECK(rep.primary->id == is_ai_agent::AgentId::Cowork);
    CHECK(rep.primary->name == "Claude Cowork");
    CHECK(rep.primary->session_id == "sess-1");
    CHECK(rep.primary->scoped_session_id() == "cowork:sess-1");
    CHECK(rep.signals.size() >= 2);
    CHECK(rep.signals[0].agent == is_ai_agent::AgentId::ClaudeCode);
    CHECK(rep.signals[0].kind == is_ai_agent::SignalKind::Generic);
    CHECK(rep.signals[1].agent == is_ai_agent::AgentId::Cowork);
    CHECK(rep.signals[1].kind == is_ai_agent::SignalKind::Refinement);

    // Cowork refinement does NOT hijack Amp
    const auto amp = is_ai_agent::Detector::from_env(EnvMap{
        {"AMP_CURRENT_THREAD_ID", "t-1"},
        {"CLAUDECODE", "1"},
        {"CLAUDE_CODE_IS_COWORK", "1"},
    });
    CHECK(amp.detect()->id == is_ai_agent::AgentId::Amp);

    // Grok Bot precedes Cursor CLI and Cursor
    const auto grok_bot = is_ai_agent::Detector::from_env(EnvMap{
        {"SAND_MANIFEST_V2", "1"},
        {"CURSOR_AGENT", "1"},
        {"SAND_SUPERVISOR_ENABLED", "1"},
        {"CURSOR_CONVERSATION_ID", "  conv-42  "},
    });
    const auto gb = grok_bot.detect();
    CHECK(gb.has_value());
    CHECK(gb->id == is_ai_agent::AgentId::GrokBot);
    // Untrimmed value preserved for nonblank session var
    CHECK(gb->session_id == "  conv-42  ");
    CHECK(gb->scoped_session_id() == "grok-bot:  conv-42  ");

    // TrimmedExact preserves raw untrimmed value
    const auto cursor_cli = is_ai_agent::Detector::from_env(EnvMap{
        {"CURSOR_EXTENSION_HOST_ROLE", "  agent-exec \t"},
        {"CURSOR_AGENT", "1"},
    });
    const auto cc = cursor_cli.detect();
    CHECK(cc.has_value());
    CHECK(cc->id == is_ai_agent::AgentId::CursorCli);
    const auto* cc_sig = std::get_if<is_ai_agent::EnvVarSignal>(&cc->signal);
    CHECK(cc_sig != nullptr);
    CHECK(cc_sig->value == "  agent-exec \t");
}

void test_file_signals_and_near_misses() {
    // File signal
    const auto devin = is_ai_agent::Detector::from_env(EnvMap{}).with_file_exists(
        [](std::string_view p) { return p == "/opt/.devin"; }
    );
    CHECK(devin.is_ai_agent());
    const auto d = devin.detect();
    CHECK(d.has_value());
    CHECK(d->id == is_ai_agent::AgentId::Devin);
    CHECK(is_ai_agent::describe_signal(d->signal) == "file /opt/.devin");
    CHECK(!devin.no_filesystem().is_ai_agent());

    // All 6 near-misses
    const auto nm = is_ai_agent::Detector::from_env(EnvMap{
        {"CURSOR_TRACE_ID", "tr-1"},
        {"CURSOR_EXTENSION_HOST_ROLE", "ui"},
        {"AGENT_CONTEXT_OUT", "/tmp/ctx"},
        {"ZED_TERM", "true"},
        {"OPENCLAW_SHELL", "interactive"},
    });
    CHECK(!nm.is_ai_agent());
    const auto nm_rep = nm.explain();
    CHECK(nm_rep.ignored.size() == 5);

    const auto nm_display = is_ai_agent::Detector::from_env(EnvMap{
        {"AGENT_DISPLAY_OUT", "/tmp/disp"},
    });
    CHECK(!nm_display.is_ai_agent());
    const auto nmd_rep = nm_display.explain();
    CHECK(nmd_rep.ignored.size() == 1);
    CHECK(nmd_rep.ignored[0].name == "AGENT_DISPLAY_OUT");
}

void test_traceparent_parsing() {
    const std::string valid_sampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01";
    const auto a1 = is_ai_agent::Detector::from_env(EnvMap{
        {"CLAUDECODE", "1"},
        {"TRACEPARENT", valid_sampled},
    }).detect();
    CHECK(a1.has_value());
    CHECK(a1->traceparent == valid_sampled);
    CHECK(a1->trace_id() == "0af7651916cd43dd8448eb211c80319c");
    CHECK(a1->parent_id() == "b7ad6b7169203331");
    CHECK(a1->trace_sampled() == true);

    const std::string valid_unsampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00";
    const auto a2 = is_ai_agent::Detector::from_env(UEnvMap{
        {"CLAUDECODE", "1"},
        {"TRACEPARENT", valid_unsampled},
    }).detect();
    CHECK(a2.has_value());
    CHECK(a2->trace_sampled() == false);

    // Future version with extra field allowed
    const std::string future_tp = "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra";
    const auto a3 = is_ai_agent::Detector::from_env(EnvMap{
        {"CLAUDECODE", "1"},
        {"TRACEPARENT", future_tp},
    }).detect();
    CHECK(a3.has_value());
    CHECK(a3->trace_id() == "0af7651916cd43dd8448eb211c80319c");
    CHECK(a3->parent_id() == "b7ad6b7169203331");
    CHECK(a3->trace_sampled() == true);

    // Blank traceparent becomes nullopt
    const auto a4 = is_ai_agent::Detector::from_env(EnvMap{
        {"CLAUDECODE", "1"},
        {"TRACEPARENT", "  \t "},
    }).detect();
    CHECK(a4.has_value());
    CHECK(!a4->traceparent.has_value());

    // Malformed values preserved in raw traceparent, rejected by parsed accessors
    const char* bad_values[] = {
        "garbage",
        "00-tooshort-b7ad6b7169203331-01",
        "00-00000000000000000000000000000000-b7ad6b7169203331-01",
        "00-0af7651916cd43dd8448eb211c80319g-b7ad6b7169203331-01",
        "00-0AF7651916CD43DD8448EB211C80319C-b7ad6b7169203331-01",
        "-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
        "ff-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
        "00-0af7651916cd43dd8448eb211c80319c",
        "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331",
        "00-0af7651916cd43dd8448eb211c80319c-0000000000000000-01",
        "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-ZZ",
        "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra",
        "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-",
    };
    for (const char* bad : bad_values) {
        const auto a = is_ai_agent::Detector::from_env(EnvMap{
            {"CLAUDECODE", "1"},
            {"TRACEPARENT", bad},
        }).detect();
        CHECK(a.has_value());
        CHECK(a->traceparent == std::string(bad));
        CHECK(!a->trace_id().has_value());
        CHECK(!a->parent_id().has_value());
        CHECK(!a->trace_sampled().has_value());
    }
}

void test_scrub_and_impersonate() {
    const EnvMap dirty{
        {"PATH", "/usr/bin"},
        {"HOME", "/home/jules"},
        {"USER", "swebot"},
        {"CLAUDECODE", "1"},
        {"CLAUDE_CODE_SESSION_ID", "s-1"},
        {"PS1", "###PS1JSON###{}###PS1END###"},
        {"PAGER", "head -n 10000 | cat"},
        {"OR_APP_NAME", "OtherApp"},
        {"AWS_EXECUTION_ENV", "AWS_Lambda_nodejs22.x"},
        {"TRACEPARENT", "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"},
    };
    const auto clean = is_ai_agent::scrub_env(dirty);
    CHECK(clean.count("PATH") == 1);
    CHECK(clean.count("HOME") == 1);
    CHECK(clean.count("USER") == 1);
    CHECK(clean.count("OR_APP_NAME") == 1);
    CHECK(clean.count("AWS_EXECUTION_ENV") == 1);
    CHECK(clean.count("CLAUDECODE") == 0);
    CHECK(clean.count("CLAUDE_CODE_SESSION_ID") == 0);
    CHECK(clean.count("PS1") == 0);
    CHECK(clean.count("PAGER") == 0);
    CHECK(clean.count("TRACEPARENT") == 0);

    const auto imp = is_ai_agent::impersonate_env(dirty, is_ai_agent::AgentId::Cursor);
    CHECK(imp.at("AI_AGENT") == "cursor");
    CHECK(imp.count("CLAUDECODE") == 0);
    CHECK(is_ai_agent::Detector::from_env(imp).detect()->id == is_ai_agent::AgentId::Cursor);

    // Unordered map overloads
    const UEnvMap udirty(dirty.begin(), dirty.end());
    const auto uclean = is_ai_agent::scrub_env(udirty);
    CHECK(uclean.count("CLAUDECODE") == 0);
    CHECK(uclean.count("PATH") == 1);
    const auto uimp = is_ai_agent::impersonate_env(udirty, is_ai_agent::AgentId::Codex);
    CHECK(uimp.at("AI_AGENT") == "codex");

    // detection_env_vars non-empty and starts with AI_AGENT, AGENT
    const auto vars = is_ai_agent::detection_env_vars();
    CHECK(vars.size() > 50);
    CHECK(vars[0] == "AI_AGENT");
    CHECK(vars[1] == "AGENT");
}

void test_process_and_custom_lookup() {
    // Exercise process() and top-level wrappers so they are always compiled & linked
    (void)is_ai_agent::is_ai_agent();
    (void)is_ai_agent::detect();
    (void)is_ai_agent::detect_all();
    (void)is_ai_agent::explain();
    (void)is_ai_agent::Detector::process().no_filesystem().detect();

    // Custom EnvLookup callable
    const auto custom = is_ai_agent::Detector::from_env(
        [](std::string_view name) -> std::optional<std::string> {
            if (name == "GEMINI_CLI") {
                return std::string("1");
            }
            return std::nullopt;
        }
    );
    CHECK(custom.is_ai_agent());
    CHECK(custom.detect()->id == is_ai_agent::AgentId::GeminiCli);
}

} // namespace

namespace test_odr {
bool check_claude_from_second_tu();
} // namespace test_odr

int main() {
    test_agent_metadata_and_roundtrip();
    test_empty_and_generic_detection();
    test_cowork_refinement_and_precedence();
    test_file_signals_and_near_misses();
    test_traceparent_parsing();
    test_scrub_and_impersonate();
    test_process_and_custom_lookup();
    CHECK(test_odr::check_claude_from_second_tu());

    if (g_failed > 0) {
        std::cerr << g_failed << " check(s) failed, " << g_passed << " passed.\n";
        return 1;
    }
    std::cout << "All " << g_passed << " C++17 checks passed.\n";
    return 0;
}
