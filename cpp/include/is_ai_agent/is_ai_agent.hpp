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

#include "generated.hpp"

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

    const std::size_t us_pos = base.find('_');
    if (us_pos != std::string_view::npos) {
        const std::string_view head = base.substr(0, us_pos);
        const std::string_view tail = base.substr(us_pos + 1);
        if (!tail.empty() && is_ascii_digit(tail[0])) {
            return classify_agent_value(head);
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
