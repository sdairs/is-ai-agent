// Zero-dependency C++17 conformance driver for spec/conformance.json.
//
// Protocol:
//   stdin:  {"list_agents": true, "cases": [...]}
//   stdout: {"agents": [...], "results": [...]}

#include "is_ai_agent/is_ai_agent.hpp"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <variant>
#include <vector>

namespace {

struct Json;
using JsonArray = std::vector<Json>;
using JsonObject = std::map<std::string, Json>;

struct Json {
    using Value = std::variant<std::nullptr_t, bool, double, std::string, JsonArray, JsonObject>;
    Value value;

    const JsonObject& as_obj() const {
        if (const auto* o = std::get_if<JsonObject>(&value)) {
            return *o;
        }
        throw std::runtime_error("expected JSON object");
    }

    const JsonArray& as_arr() const {
        if (const auto* a = std::get_if<JsonArray>(&value)) {
            return *a;
        }
        throw std::runtime_error("expected JSON array");
    }

    const std::string& as_str() const {
        if (const auto* s = std::get_if<std::string>(&value)) {
            return *s;
        }
        throw std::runtime_error("expected JSON string");
    }

    bool as_bool() const {
        if (const auto* b = std::get_if<bool>(&value)) {
            return *b;
        }
        throw std::runtime_error("expected JSON bool");
    }

    bool is_null() const noexcept {
        return std::holds_alternative<std::nullptr_t>(value);
    }

    bool is_str() const noexcept {
        return std::holds_alternative<std::string>(value);
    }
};

class Parser {
public:
    explicit Parser(std::string_view input) : input_(input), pos_(0) {}

    Json parse_value() {
        skip_ws();
        if (pos_ >= input_.size()) {
            throw std::runtime_error("unexpected EOF");
        }
        const char c = input_[pos_];
        switch (c) {
            case '{': return parse_object();
            case '[': return parse_array();
            case '"': return Json{parse_string()};
            case 't': consume_lit("true"); return Json{true};
            case 'f': consume_lit("false"); return Json{false};
            case 'n': consume_lit("null"); return Json{nullptr};
            default:
                if (c == '-' || (c >= '0' && c <= '9')) {
                    return parse_number();
                }
                throw std::runtime_error("unexpected character in JSON");
        }
    }

private:
    void skip_ws() noexcept {
        while (pos_ < input_.size()) {
            const char c = input_[pos_];
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                ++pos_;
            } else {
                break;
            }
        }
    }

    void expect(char expected) {
        skip_ws();
        if (pos_ >= input_.size() || input_[pos_] != expected) {
            throw std::runtime_error("unexpected token in JSON");
        }
        ++pos_;
    }

    void consume_lit(std::string_view lit) {
        if (input_.substr(pos_, lit.size()) != lit) {
            throw std::runtime_error("invalid JSON literal");
        }
        pos_ += lit.size();
    }

    Json parse_number() {
        if (pos_ < input_.size() && input_[pos_] == '-') {
            ++pos_;
        }
        while (pos_ < input_.size()) {
            const char c = input_[pos_];
            if ((c >= '0' && c <= '9') || c == '.' || c == 'e' || c == 'E' || c == '+' || c == '-') {
                ++pos_;
            } else {
                break;
            }
        }
        return Json{0.0};
    }

    std::uint16_t parse_hex4() {
        if (pos_ + 4 > input_.size()) {
            throw std::runtime_error("truncated \\u escape");
        }
        std::uint16_t val = 0;
        for (int i = 0; i < 4; ++i) {
            const char c = input_[pos_++];
            val = static_cast<std::uint16_t>(val << 4u);
            if (c >= '0' && c <= '9') {
                val = static_cast<std::uint16_t>(val | static_cast<std::uint16_t>(c - '0'));
            } else if (c >= 'a' && c <= 'f') {
                val = static_cast<std::uint16_t>(val | static_cast<std::uint16_t>(c - 'a' + 10));
            } else if (c >= 'A' && c <= 'F') {
                val = static_cast<std::uint16_t>(val | static_cast<std::uint16_t>(c - 'A' + 10));
            } else {
                throw std::runtime_error("invalid hex digit in \\u escape");
            }
        }
        return val;
    }

    static void append_utf8(std::string& out, std::uint32_t cp) {
        if (cp <= 0x7Fu) {
            out.push_back(static_cast<char>(cp));
        } else if (cp <= 0x7FFu) {
            out.push_back(static_cast<char>(0xC0u | (cp >> 6u)));
            out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        } else if (cp <= 0xFFFFu) {
            out.push_back(static_cast<char>(0xE0u | (cp >> 12u)));
            out.push_back(static_cast<char>(0x80u | ((cp >> 6u) & 0x3Fu)));
            out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        } else {
            out.push_back(static_cast<char>(0xF0u | (cp >> 18u)));
            out.push_back(static_cast<char>(0x80u | ((cp >> 12u) & 0x3Fu)));
            out.push_back(static_cast<char>(0x80u | ((cp >> 6u) & 0x3Fu)));
            out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        }
    }

    std::string parse_string() {
        expect('"');
        std::string out;
        while (pos_ < input_.size()) {
            const char c = input_[pos_++];
            if (c == '"') {
                return out;
            }
            if (c == '\\') {
                if (pos_ >= input_.size()) {
                    throw std::runtime_error("unterminated escape");
                }
                const char esc = input_[pos_++];
                switch (esc) {
                    case '"': out.push_back('"'); break;
                    case '\\': out.push_back('\\'); break;
                    case '/': out.push_back('/'); break;
                    case 'b': out.push_back('\b'); break;
                    case 'f': out.push_back('\f'); break;
                    case 'n': out.push_back('\n'); break;
                    case 'r': out.push_back('\r'); break;
                    case 't': out.push_back('\t'); break;
                    case 'u': {
                        const std::uint16_t code = parse_hex4();
                        if (code >= 0xD800u && code <= 0xDBFFu) {
                            if (pos_ + 2 > input_.size() || input_[pos_] != '\\' || input_[pos_ + 1] != 'u') {
                                throw std::runtime_error("expected low surrogate");
                            }
                            pos_ += 2;
                            const std::uint16_t low = parse_hex4();
                            const std::uint32_t cp =
                                0x10000u +
                                ((static_cast<std::uint32_t>(code - 0xD800u) << 10u) |
                                 static_cast<std::uint32_t>(low - 0xDC00u));
                            append_utf8(out, cp);
                        } else {
                            append_utf8(out, static_cast<std::uint32_t>(code));
                        }
                        break;
                    }
                    default:
                        throw std::runtime_error("invalid JSON escape");
                }
            } else {
                out.push_back(c);
            }
        }
        throw std::runtime_error("unterminated JSON string");
    }

    Json parse_array() {
        expect('[');
        JsonArray items;
        skip_ws();
        if (pos_ < input_.size() && input_[pos_] == ']') {
            ++pos_;
            return Json{std::move(items)};
        }
        for (;;) {
            items.push_back(parse_value());
            skip_ws();
            if (pos_ >= input_.size()) {
                throw std::runtime_error("unterminated array");
            }
            if (input_[pos_] == ',') {
                ++pos_;
            } else if (input_[pos_] == ']') {
                ++pos_;
                return Json{std::move(items)};
            } else {
                throw std::runtime_error("expected ',' or ']' in array");
            }
        }
    }

    Json parse_object() {
        expect('{');
        JsonObject map;
        skip_ws();
        if (pos_ < input_.size() && input_[pos_] == '}') {
            ++pos_;
            return Json{std::move(map)};
        }
        for (;;) {
            skip_ws();
            std::string key = parse_string();
            expect(':');
            Json val = parse_value();
            map.insert_or_assign(std::move(key), std::move(val));
            skip_ws();
            if (pos_ >= input_.size()) {
                throw std::runtime_error("unterminated object");
            }
            if (input_[pos_] == ',') {
                ++pos_;
            } else if (input_[pos_] == '}') {
                ++pos_;
                return Json{std::move(map)};
            } else {
                throw std::runtime_error("expected ',' or '}' in object");
            }
        }
    }

    std::string_view input_;
    std::size_t pos_;
};

std::string json_str(std::string_view value) {
    std::string out;
    out.reserve(value.size() + 2);
    out.push_back('"');
    for (char ch : value) {
        const auto u = static_cast<unsigned char>(ch);
        switch (ch) {
            case '"': out.append("\\\""); break;
            case '\\': out.append("\\\\"); break;
            case '\b': out.append("\\b"); break;
            case '\f': out.append("\\f"); break;
            case '\n': out.append("\\n"); break;
            case '\r': out.append("\\r"); break;
            case '\t': out.append("\\t"); break;
            default:
                if (u < 0x20u) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(u));
                    out.append(buf);
                } else {
                    out.push_back(ch);
                }
                break;
        }
    }
    out.push_back('"');
    return out;
}

std::string json_opt_str(const std::optional<std::string>& v) {
    return v ? json_str(*v) : std::string("null");
}

std::string json_opt_sv(std::optional<std::string_view> v) {
    return v ? json_str(*v) : std::string("null");
}

std::string json_bool(bool b) {
    return b ? std::string("true") : std::string("false");
}

std::string json_opt_bool(std::optional<bool> v) {
    if (!v) {
        return "null";
    }
    return *v ? "true" : "false";
}

std::string join_csv(const std::vector<std::string>& items) {
    std::string out;
    for (std::size_t i = 0; i < items.size(); ++i) {
        if (i > 0) {
            out.push_back(',');
        }
        out.append(items[i]);
    }
    return out;
}

std::string signal_to_json(const is_ai_agent::Signal& signal) {
    if (const auto* env = std::get_if<is_ai_agent::EnvVarSignal>(&signal)) {
        return std::string("{\"type\":\"env\",\"name\":") + json_str(env->name) +
               ",\"value\":" + json_str(env->value) + "}";
    }
    const auto& file = std::get<is_ai_agent::FileSignal>(signal);
    return std::string("{\"type\":\"file\",\"path\":") + json_str(file.path) + "}";
}

std::string agent_to_json(const is_ai_agent::Agent& agent) {
    const auto scoped = agent.scoped_session_id();
    return std::string("{\"id\":") + json_str(is_ai_agent::to_string(agent.id)) +
           ",\"name\":" + json_str(agent.name) +
           ",\"is_known\":" + json_bool(agent.is_known()) +
           ",\"signal\":" + signal_to_json(agent.signal) +
           ",\"session_id\":" + json_opt_str(agent.session_id) +
           ",\"scoped_session_id\":" + json_opt_str(scoped) +
           ",\"traceparent\":" + json_opt_str(agent.traceparent) +
           ",\"trace_id\":" + json_opt_sv(agent.trace_id()) +
           ",\"parent_id\":" + json_opt_sv(agent.parent_id()) +
           ",\"trace_sampled\":" + json_opt_bool(agent.trace_sampled()) +
           "}";
}

std::string opt_agent_to_json(const std::optional<is_ai_agent::Agent>& agent) {
    return agent ? agent_to_json(*agent) : std::string("null");
}

std::string matched_signal_to_json(const is_ai_agent::MatchedSignal& sig) {
    return std::string("{\"agent\":") + json_str(is_ai_agent::to_string(sig.agent)) +
           ",\"kind\":" + json_str(is_ai_agent::to_string(sig.kind)) +
           ",\"signal\":" + signal_to_json(sig.signal) + "}";
}

std::string ignored_signal_to_json(const is_ai_agent::IgnoredSignal& ig) {
    return std::string("{\"name\":") + json_str(ig.name) +
           ",\"value\":" + json_str(ig.value) +
           ",\"reason\":" + json_str(ig.reason) + "}";
}

std::string report_to_json(const is_ai_agent::DetectionReport& report) {
    std::vector<std::string> matches;
    matches.reserve(report.matches.size());
    for (const auto& m : report.matches) {
        matches.push_back(agent_to_json(m));
    }
    std::vector<std::string> signals;
    signals.reserve(report.signals.size());
    for (const auto& s : report.signals) {
        signals.push_back(matched_signal_to_json(s));
    }
    std::vector<std::string> ignored;
    ignored.reserve(report.ignored.size());
    for (const auto& ig : report.ignored) {
        ignored.push_back(ignored_signal_to_json(ig));
    }
    return std::string("{\"primary\":") + opt_agent_to_json(report.primary) +
           ",\"matches\":[" + join_csv(matches) +
           "],\"signals\":[" + join_csv(signals) +
           "],\"ignored\":[" + join_csv(ignored) + "]}";
}

std::map<std::string, std::string> env_map_from_json(const Json& val) {
    std::map<std::string, std::string> out;
    for (const auto& kv : val.as_obj()) {
        out.emplace(kv.first, kv.second.as_str());
    }
    return out;
}

std::string env_map_to_json(const std::map<std::string, std::string>& env) {
    std::vector<std::string> entries;
    entries.reserve(env.size());
    for (const auto& kv : env) {
        entries.push_back(json_str(kv.first) + ":" + json_str(kv.second));
    }
    return "{" + join_csv(entries) + "}";
}

std::string run_case(const JsonObject& c) {
    const std::string& id = c.at("id").as_str();
    const std::string& kind = c.at("kind").as_str();

    if (kind == "explain") {
        const auto env = env_map_from_json(c.at("env"));
        std::set<std::string> files;
        const auto files_it = c.find("files");
        if (files_it != c.end()) {
            for (const auto& f : files_it->second.as_arr()) {
                files.insert(f.as_str());
            }
        }
        const auto detector = is_ai_agent::Detector::from_env(env).with_file_exists(
            [files](std::string_view p) { return files.find(std::string(p)) != files.end(); }
        );
        const bool is_agent = detector.is_ai_agent();
        const auto detected = detector.detect();
        const auto all_agents = detector.detect_all();
        std::vector<std::string> all_json;
        all_json.reserve(all_agents.size());
        for (const auto& a : all_agents) {
            all_json.push_back(agent_to_json(a));
        }
        const auto report = detector.explain();
        return std::string("{\"id\":") + json_str(id) +
               ",\"is_ai_agent\":" + json_bool(is_agent) +
               ",\"detect\":" + opt_agent_to_json(detected) +
               ",\"detect_all\":[" + join_csv(all_json) +
               "],\"explain\":" + report_to_json(report) + "}";
    }

    if (kind == "parse_agent_id") {
        const std::string& input = c.at("input").as_str();
        const auto parsed = is_ai_agent::parse_agent_id(input);
        if (parsed) {
            return std::string("{\"id\":") + json_str(id) +
                   ",\"ok\":true,\"agent_id\":" + json_str(is_ai_agent::to_string(*parsed)) + "}";
        }
        return std::string("{\"id\":") + json_str(id) + ",\"ok\":false,\"agent_id\":null}";
    }

    if (kind == "from_generic_env") {
        const std::string& input = c.at("input").as_str();
        const auto parsed = is_ai_agent::agent_id_from_generic_env(input);
        const std::optional<std::string_view> slug =
            parsed ? std::optional<std::string_view>(is_ai_agent::to_string(*parsed)) : std::nullopt;
        return std::string("{\"id\":") + json_str(id) +
               ",\"agent_id\":" + json_opt_sv(slug) + "}";
    }

    if (kind == "scrub_env") {
        const auto env = env_map_from_json(c.at("env"));
        std::map<std::string, std::string> out;
        const auto imp_it = c.find("impersonate");
        if (imp_it != c.end() && imp_it->second.is_str()) {
            const auto target = is_ai_agent::parse_agent_id(imp_it->second.as_str());
            if (!target) {
                throw std::runtime_error("invalid impersonate slug");
            }
            out = is_ai_agent::impersonate_env(env, *target);
        } else if (imp_it == c.end() || imp_it->second.is_null()) {
            out = is_ai_agent::scrub_env(env);
        } else {
            throw std::runtime_error("unexpected impersonate value");
        }
        return std::string("{\"id\":") + json_str(id) + ",\"env\":" + env_map_to_json(out) + "}";
    }

    throw std::runtime_error("unknown conformance case kind: " + kind);
}

std::string render_agents() {
    std::vector<std::string> items;
    const auto& all = is_ai_agent::all_agent_ids();
    items.reserve(all.size());
    for (const is_ai_agent::AgentId id : all) {
        const auto aliases = is_ai_agent::agent_aliases(id);
        std::vector<std::string> alias_json;
        alias_json.reserve(aliases.size());
        for (const std::string_view a : aliases) {
            alias_json.push_back(json_str(a));
        }
        items.push_back(
            std::string("{\"id\":") + json_str(is_ai_agent::to_string(id)) +
            ",\"name\":" + json_str(is_ai_agent::agent_name(id)) +
            ",\"aliases\":[" + join_csv(alias_json) +
            "],\"has_session_id\":" + json_bool(is_ai_agent::has_session_id_support(id)) + "}"
        );
    }
    return "[" + join_csv(items) + "]";
}

} // namespace

int main() {
    std::ostringstream buffer;
    buffer << std::cin.rdbuf();
    const std::string input = buffer.str();

    Parser parser(input);
    const Json root = parser.parse_value();
    const JsonObject& obj = root.as_obj();

    bool list_agents = false;
    if (const auto it = obj.find("list_agents"); it != obj.end()) {
        list_agents = it->second.as_bool();
    }

    const std::string agents_json = list_agents ? render_agents() : std::string("[]");

    std::vector<std::string> results;
    if (const auto it = obj.find("cases"); it != obj.end()) {
        const JsonArray& cases = it->second.as_arr();
        results.reserve(cases.size());
        for (const Json& c : cases) {
            results.push_back(run_case(c.as_obj()));
        }
    }

    std::cout << "{\"agents\":" << agents_json << ",\"results\":[" << join_csv(results) << "]}\n";
    return 0;
}
