"""Generate C++17 lookup tables (cpp/include/is_ai_agent/generated.hpp) and
amalgamated single header (cpp/single_include/is_ai_agent.hpp) from spec/rules.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .spec import detection_env_vars, slug_to_enum

ROOT = Path(__file__).resolve().parents[2]
HEADER_PATH = ROOT / "cpp" / "include" / "is_ai_agent" / "is_ai_agent.hpp"
GENERATED_REL = Path("cpp/include/is_ai_agent/generated.hpp")
SINGLE_HEADER_REL = Path("cpp/single_include/is_ai_agent.hpp")

INCLUDE_MARKER = '#include "generated.hpp"'


def cpp_str(value: str) -> str:
    """Format a Python string as a C++ UTF-8 double-quoted string literal."""
    # json.dumps produces valid C++ escapes for ASCII and control chars;
    # keep ensure_ascii=False for UTF-8 and escape trigraph-like sequences safely.
    escaped = json.dumps(value, ensure_ascii=False)
    return escaped.replace("??", r"?\?")


def cpp_sv(value: str) -> str:
    """Format a Python string as a std::string_view literal expression."""
    return f"std::string_view({cpp_str(value)}, {len(value.encode('utf-8'))})"


class PredicateEmitter:
    """Emit constexpr C++17 EnvPredicate expressions and helper arrays for `all`."""

    def __init__(self) -> None:
        self.group_decls: list[str] = []
        self._counter = 0

    def expr(self, pred: dict[str, Any]) -> str:
        op = pred["op"]
        if op == "nonempty":
            return f"EnvPredicate::nonempty({cpp_sv(pred['var'])})"
        if op == "nonblank":
            return f"EnvPredicate::nonblank({cpp_sv(pred['var'])})"
        if op == "exact":
            return f"EnvPredicate::exact({cpp_sv(pred['var'])}, {cpp_sv(pred['value'])})"
        if op == "trimmed_exact":
            return (
                f"EnvPredicate::trimmed_exact({cpp_sv(pred['var'])}, {cpp_sv(pred['value'])})"
            )
        if op == "contains":
            return f"EnvPredicate::contains({cpp_sv(pred['var'])}, {cpp_sv(pred['value'])})"
        if op == "all":
            child_exprs = [self.expr(c) for c in pred["predicates"]]
            group_name = f"kPredGroup_{self._counter}"
            self._counter += 1
            decl_lines = [f"inline constexpr EnvPredicate {group_name}[] = {{"]
            for c_expr in child_exprs:
                decl_lines.append(f"    {c_expr},")
            decl_lines.append("};")
            self.group_decls.append("\n".join(decl_lines))
            return f"EnvPredicate::all({group_name})"
        raise ValueError(f"Unsupported predicate op: {op!r}")


def render_generated_body(spec: dict[str, Any]) -> str:
    """Render the namespace is_ai_agent { ... } body of generated.hpp."""
    enum_map = slug_to_enum(spec)
    agents = spec["agents"]
    unknown = spec["generic"]["unknown"]

    lines: list[str] = [
        "namespace is_ai_agent {",
        "",
        "/// Canonical identifier for a known agent, or AgentId::Unknown when an",
        "/// agent is present but its specific identity cannot be determined.",
        "enum class AgentId {",
    ]

    for agent in agents:
        lines.append(f"    /// {agent['doc']}")
        lines.append(f"    {agent['enum_name']},")
    lines.append(f"    /// {unknown['doc']}")
    lines.append(f"    {unknown['enum_name']},")
    lines.append("};")
    lines.append("")

    # kAllAgentIds + all_agent_ids()
    lines.append(
        f"inline constexpr std::array<AgentId, {len(agents)}> kAllAgentIds = {{{{"
    )
    for agent in agents:
        lines.append(f"    AgentId::{agent['enum_name']},")
    lines.append("}};")
    lines.append("")
    lines.append(
        f"inline constexpr const std::array<AgentId, {len(agents)}>& all_agent_ids() noexcept {{"
    )
    lines.append("    return kAllAgentIds;")
    lines.append("}")
    lines.append("")

    # is_known()
    lines.append("inline constexpr bool is_known(AgentId id) noexcept {")
    lines.append(f"    return id != AgentId::{unknown['enum_name']};")
    lines.append("}")
    lines.append("")

    # to_string(AgentId)
    lines.append("inline constexpr std::string_view to_string(AgentId id) noexcept {")
    lines.append("    switch (id) {")
    for agent in agents:
        lines.append(
            f"        case AgentId::{agent['enum_name']}: return {cpp_sv(agent['slug'])};"
        )
    lines.append(
        f"        case AgentId::{unknown['enum_name']}: return {cpp_sv(unknown['slug'])};"
    )
    lines.append("    }")
    lines.append(f"    return {cpp_sv(unknown['slug'])};")
    lines.append("}")
    lines.append("")

    # agent_name(AgentId)
    lines.append("inline constexpr std::string_view agent_name(AgentId id) noexcept {")
    lines.append("    switch (id) {")
    for agent in agents:
        lines.append(
            f"        case AgentId::{agent['enum_name']}: return {cpp_sv(agent['name'])};"
        )
    lines.append(
        f"        case AgentId::{unknown['enum_name']}: return {cpp_sv(unknown['name'])};"
    )
    lines.append("    }")
    lines.append(f"    return {cpp_sv(unknown['name'])};")
    lines.append("}")
    lines.append("")

    # agent_aliases(AgentId)
    lines.append("inline std::vector<std::string_view> agent_aliases(AgentId id) {")
    lines.append("    switch (id) {")
    for agent in agents:
        all_names = [agent["slug"], *agent["aliases"]]
        items = ", ".join(cpp_sv(a) for a in all_names)
        lines.append(f"        case AgentId::{agent['enum_name']}: return {{{items}}};")
    lines.append(f"        case AgentId::{unknown['enum_name']}: return {{}};")
    lines.append("    }")
    lines.append("    return {};")
    lines.append("}")
    lines.append("")

    # detail namespace
    lines.append("namespace detail {")
    lines.append("")
    lines.append("enum class PredicateOp {")
    lines.append("    Nonempty,")
    lines.append("    Nonblank,")
    lines.append("    Exact,")
    lines.append("    TrimmedExact,")
    lines.append("    Contains,")
    lines.append("    All,")
    lines.append("};")
    lines.append("")
    lines.append("struct EnvPredicate {")
    lines.append("    PredicateOp op;")
    lines.append("    std::string_view var;")
    lines.append("    std::string_view value;")
    lines.append("    const EnvPredicate* children;")
    lines.append("    std::size_t child_count;")
    lines.append("")
    lines.append(
        "    static constexpr EnvPredicate nonempty(std::string_view v) noexcept {"
    )
    lines.append("        return {PredicateOp::Nonempty, v, {}, nullptr, 0};")
    lines.append("    }")
    lines.append(
        "    static constexpr EnvPredicate nonblank(std::string_view v) noexcept {"
    )
    lines.append("        return {PredicateOp::Nonblank, v, {}, nullptr, 0};")
    lines.append("    }")
    lines.append(
        "    static constexpr EnvPredicate exact(std::string_view v, std::string_view val) noexcept {"
    )
    lines.append("        return {PredicateOp::Exact, v, val, nullptr, 0};")
    lines.append("    }")
    lines.append(
        "    static constexpr EnvPredicate trimmed_exact(std::string_view v, std::string_view val) noexcept {"
    )
    lines.append("        return {PredicateOp::TrimmedExact, v, val, nullptr, 0};")
    lines.append("    }")
    lines.append(
        "    static constexpr EnvPredicate contains(std::string_view v, std::string_view val) noexcept {"
    )
    lines.append("        return {PredicateOp::Contains, v, val, nullptr, 0};")
    lines.append("    }")
    lines.append("    template <std::size_t N>")
    lines.append(
        "    static constexpr EnvPredicate all(const EnvPredicate (&preds)[N]) noexcept {"
    )
    lines.append("        return {PredicateOp::All, {}, {}, preds, N};")
    lines.append("    }")
    lines.append("};")
    lines.append("")
    lines.append("struct PredicateSpan {")
    lines.append("    const EnvPredicate* data;")
    lines.append("    std::size_t count;")
    lines.append("};")
    lines.append("")
    lines.append("struct AliasEntry {")
    lines.append("    std::string_view alias;")
    lines.append("    AgentId agent;")
    lines.append("};")
    lines.append("")
    lines.append("struct RuleEntry {")
    lines.append("    EnvPredicate predicate;")
    lines.append("    AgentId agent;")
    lines.append("};")
    lines.append("")
    lines.append("struct FileSignalEntry {")
    lines.append("    std::string_view path;")
    lines.append("    AgentId agent;")
    lines.append("};")
    lines.append("")
    lines.append("struct RefinementEntry {")
    lines.append("    AgentId from;")
    lines.append("    AgentId to;")
    lines.append("    EnvPredicate predicate;")
    lines.append("};")
    lines.append("")
    lines.append("struct NearMissEntry {")
    lines.append("    EnvPredicate when;")
    lines.append("    EnvPredicate unless;")
    lines.append("    std::string_view reason;")
    lines.append("};")
    lines.append("")
    lines.append("struct ScrubRemovalEntry {")
    lines.append("    std::string_view var;")
    lines.append("    EnvPredicate predicate;")
    lines.append("};")
    lines.append("")

    # Sorted alias table for O(log N) binary search
    alias_pairs: list[tuple[str, str]] = []
    for agent in agents:
        alias_pairs.append((agent["slug"], agent["enum_name"]))
        for alias in agent["aliases"]:
            alias_pairs.append((alias, agent["enum_name"]))
    alias_pairs.sort(key=lambda item: item[0])

    lines.append(
        f"inline constexpr std::array<AliasEntry, {len(alias_pairs)}> kAliasTable = {{{{"
    )
    for alias, enum_name in alias_pairs:
        lines.append(f"    {{{cpp_sv(alias)}, AgentId::{enum_name}}},")
    lines.append("}};")
    lines.append("")

    # Generic constants
    generic_vars = spec["generic"]["vars"]
    falsy_vals = spec["generic"]["falsy_values"]
    truthy_vals = spec["generic"]["truthy_values"]

    lines.append(
        f"inline constexpr std::array<std::string_view, {len(generic_vars)}> kGenericVars = {{{{"
    )
    for v in generic_vars:
        lines.append(f"    {cpp_sv(v)},")
    lines.append("}};")
    lines.append("")

    lines.append(
        f"inline constexpr std::array<std::string_view, {len(falsy_vals)}> kFalsyValues = {{{{"
    )
    for v in falsy_vals:
        lines.append(f"    {cpp_sv(v)},")
    lines.append("}};")
    lines.append("")

    lines.append(
        f"inline constexpr std::array<std::string_view, {len(truthy_vals)}> kTruthyValues = {{{{"
    )
    for v in truthy_vals:
        lines.append(f"    {cpp_sv(v)},")
    lines.append("}};")
    lines.append("")

    lines.append(
        f"inline constexpr std::string_view kTraceparentVar = {cpp_sv(spec['traceparent_var'])};"
    )
    lines.append("")

    # Collect all predicates via PredicateEmitter so helper group arrays are declared first
    emitter = PredicateEmitter()

    session_tables: list[tuple[str, str, list[str]]] = []
    for agent in agents:
        sv = agent["session_vars"]
        if sv:
            arr_name = f"kSessionRules_{agent['enum_name']}"
            preds = [emitter.expr(p) for p in sv]
            session_tables.append((agent["enum_name"], arr_name, preds))

    rule_entries: list[tuple[str, str]] = [
        (emitter.expr(rule["predicate"]), enum_map[rule["agent"]])
        for rule in spec["rules"]
    ]

    refinement_entries: list[tuple[str, str, str]] = [
        (enum_map[ref["from"]], enum_map[ref["to"]], emitter.expr(ref["predicate"]))
        for ref in spec["refinements"]
    ]

    near_miss_entries: list[tuple[str, str, str]] = [
        (emitter.expr(nm["when"]), emitter.expr(nm["unless"]), nm["reason"])
        for nm in spec["near_misses"]
    ]

    scrub_cond_entries: list[tuple[str, str]] = [
        (cond["var"], emitter.expr(cond["predicate"]))
        for cond in spec["scrub"]["conditional_removals"]
    ]

    # Emit helper group arrays
    for decl in emitter.group_decls:
        lines.append(decl)
        lines.append("")

    # Session rules per agent
    for _enum_name, arr_name, preds in session_tables:
        lines.append(
            f"inline constexpr std::array<EnvPredicate, {len(preds)}> {arr_name} = {{{{"
        )
        for p in preds:
            lines.append(f"    {p},")
        lines.append("}};")
        lines.append("")

    lines.append("inline constexpr PredicateSpan session_rules_for(AgentId id) noexcept {")
    lines.append("    switch (id) {")
    for enum_name, arr_name, _preds in session_tables:
        lines.append(
            f"        case AgentId::{enum_name}: return {{{arr_name}.data(), {arr_name}.size()}};"
        )
    lines.append("        default: return {nullptr, 0};")
    lines.append("    }")
    lines.append("}")
    lines.append("")

    # kRules
    lines.append(
        f"inline constexpr std::array<RuleEntry, {len(rule_entries)}> kRules = {{{{"
    )
    for pred_expr, agent_enum in rule_entries:
        lines.append(f"    {{{pred_expr}, AgentId::{agent_enum}}},")
    lines.append("}};")
    lines.append("")

    # kFileSignals
    file_signals = spec["file_signals"]
    lines.append(
        f"inline constexpr std::array<FileSignalEntry, {len(file_signals)}> kFileSignals = {{{{"
    )
    for fs in file_signals:
        lines.append(f"    {{{cpp_sv(fs['path'])}, AgentId::{enum_map[fs['agent']]}}},")
    lines.append("}};")
    lines.append("")

    # kRefinements
    lines.append(
        f"inline constexpr std::array<RefinementEntry, {len(refinement_entries)}> kRefinements = {{{{"
    )
    for from_e, to_e, pred_expr in refinement_entries:
        lines.append(f"    {{AgentId::{from_e}, AgentId::{to_e}, {pred_expr}}},")
    lines.append("}};")
    lines.append("")

    # kNearMisses
    lines.append(
        f"inline constexpr std::array<NearMissEntry, {len(near_miss_entries)}> kNearMisses = {{{{"
    )
    for when_e, unless_e, reason in near_miss_entries:
        lines.append(f"    {{{when_e}, {unless_e}, {cpp_sv(reason)}}},")
    lines.append("}};")
    lines.append("")

    # kSharedAmbientVars
    ambient_vars = spec["scrub"]["shared_ambient_vars"]
    lines.append(
        f"inline constexpr std::array<std::string_view, {len(ambient_vars)}> kSharedAmbientVars = {{{{"
    )
    for var in ambient_vars:
        lines.append(f"    {cpp_sv(var)},")
    lines.append("}};")
    lines.append("")

    # kScrubConditionalRemovals
    lines.append(
        f"inline constexpr std::array<ScrubRemovalEntry, {len(scrub_cond_entries)}> kScrubConditionalRemovals = {{{{"
    )
    for var, pred_expr in scrub_cond_entries:
        lines.append(f"    {{{cpp_sv(var)}, {pred_expr}}},")
    lines.append("}};")
    lines.append("")

    # kDetectionEnvVars
    det_vars = detection_env_vars(spec)
    lines.append(
        f"inline constexpr std::array<std::string_view, {len(det_vars)}> kDetectionEnvVars = {{{{"
    )
    for var in det_vars:
        lines.append(f"    {cpp_sv(var)},")
    lines.append("}};")
    lines.append("")
    lines.append("} // namespace detail")
    lines.append("")
    lines.append("inline constexpr bool has_session_id_support(AgentId id) noexcept {")
    lines.append("    return detail::session_rules_for(id).count > 0;")
    lines.append("}")
    lines.append("")
    lines.append("} // namespace is_ai_agent")

    return "\n".join(lines)


def render_generated_hpp(body: str) -> str:
    """Wrap the generated body in standalone header guards."""
    header = [
        "// @generated by scripts/generate.py from spec/rules.json — do not edit by hand.",
        "#pragma once",
        "#ifndef IS_AI_AGENT_GENERATED_HPP",
        "#define IS_AI_AGENT_GENERATED_HPP",
        "",
        "#include <array>",
        "#include <cstddef>",
        "#include <string_view>",
        "#include <vector>",
        "",
        body,
        "",
        "#endif // IS_AI_AGENT_GENERATED_HPP",
        "",
    ]
    return "\n".join(header)


def render_single_header(main_header: str, body: str) -> str:
    """Amalgamate is_ai_agent.hpp with the generated body inline."""
    if INCLUDE_MARKER not in main_header:
        raise ValueError(
            f"Expected {INCLUDE_MARKER!r} in {HEADER_PATH} for single-header amalgamation"
        )
    banner = (
        "// @generated amalgamated single-header by scripts/generate.py from "
        "spec/rules.json and cpp/include/is_ai_agent/is_ai_agent.hpp — do not edit by hand.\n"
    )
    inlined = (
        "// --- Begin generated.hpp (inlined) ---\n"
        f"{body}\n"
        "// --- End generated.hpp (inlined) ---"
    )
    return banner + main_header.replace(INCLUDE_MARKER, inlined, 1)


def generate(spec: dict[str, Any]) -> dict[Path, str]:
    """Generate cpp/include/is_ai_agent/generated.hpp and cpp/single_include/is_ai_agent.hpp."""
    body = render_generated_body(spec)
    outputs: dict[Path, str] = {
        GENERATED_REL: render_generated_hpp(body),
    }
    if HEADER_PATH.exists():
        main_header = HEADER_PATH.read_text(encoding="utf-8")
        outputs[SINGLE_HEADER_REL] = render_single_header(main_header, body)
    return outputs
