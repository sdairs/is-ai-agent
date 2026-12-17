"""Load, validate, and query the declarative spec/rules.json specification."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ENV_VAR_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")
ENUM_NAME_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ALIAS_RE = re.compile(r"^[a-z0-9]+([_-][a-z0-9]+)*$")


def load_version(root: Path) -> str:
    """Read and validate the shared monorepo VERSION file."""
    version_path = root / "VERSION"
    version = version_path.read_text(encoding="utf-8").strip()
    if not version:
        raise ValueError(f"{version_path} is empty")
    return version


def validate_predicate(pred: Any, context: str) -> None:
    """Validate a single EnvPredicate node recursively."""
    if not isinstance(pred, dict):
        raise ValueError(f"{context}: predicate must be an object, got {type(pred).__name__}")
    op = pred.get("op")
    if op in ("nonempty", "nonblank"):
        if set(pred) != {"op", "var"}:
            raise ValueError(f"{context}: {op!r} predicate must have exact keys ('op', 'var')")
        var = pred["var"]
        if not isinstance(var, str) or not ENV_VAR_RE.match(var):
            raise ValueError(f"{context}: invalid env var name {var!r}")
    elif op in ("exact", "trimmed_exact", "contains"):
        if set(pred) != {"op", "var", "value"}:
            raise ValueError(
                f"{context}: {op!r} predicate must have exact keys ('op', 'var', 'value')"
            )
        var = pred["var"]
        if not isinstance(var, str) or not ENV_VAR_RE.match(var):
            raise ValueError(f"{context}: invalid env var name {var!r}")
        if not isinstance(pred["value"], str):
            raise ValueError(f"{context}: predicate value must be a string")
    elif op == "all":
        if set(pred) != {"op", "predicates"}:
            raise ValueError(f"{context}: 'all' predicate must have exact keys ('op', 'predicates')")
        sub = pred["predicates"]
        if not isinstance(sub, list) or not sub:
            raise ValueError(f"{context}: 'all' predicate requires a non-empty list")
        for idx, child in enumerate(sub):
            validate_predicate(child, f"{context}.predicates[{idx}]")
    else:
        raise ValueError(f"{context}: unknown predicate op {op!r}")


def collect_predicate_vars(pred: dict[str, Any], out: list[str]) -> None:
    """Append unique env var names referenced by a predicate in declaration order."""
    op = pred["op"]
    if op == "all":
        for child in pred["predicates"]:
            collect_predicate_vars(child, out)
    else:
        var = pred["var"]
        if var not in out:
            out.append(var)


def validate_spec(spec: Any) -> dict[str, Any]:
    """Perform structural and semantic validation on spec/rules.json."""
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")

    required_top = {
        "spec_version",
        "generic",
        "traceparent_var",
        "agents",
        "rules",
        "file_signals",
        "refinements",
        "near_misses",
        "scrub",
    }
    missing = required_top - set(spec)
    extra = set(spec) - required_top
    if missing or extra:
        raise ValueError(f"spec top-level key mismatch: missing={sorted(missing)}, extra={sorted(extra)}")

    if spec["spec_version"] != 1:
        raise ValueError(f"unsupported spec_version: {spec['spec_version']!r}")

    generic = spec["generic"]
    if not isinstance(generic, dict):
        raise ValueError("generic must be an object")
    for key in ("vars", "falsy_values", "truthy_values"):
        vals = generic.get(key)
        if not isinstance(vals, list) or not vals or not all(isinstance(v, str) and v for v in vals):
            raise ValueError(f"generic.{key} must be a non-empty list of non-empty strings")
        if len(set(vals)) != len(vals):
            raise ValueError(f"generic.{key} contains duplicates")
    for var in generic["vars"]:
        if not ENV_VAR_RE.match(var):
            raise ValueError(f"generic.vars contains invalid env var name {var!r}")

    unknown = generic.get("unknown")
    if not isinstance(unknown, dict) or set(unknown) != {"enum_name", "slug", "name", "doc"}:
        raise ValueError("generic.unknown must have keys enum_name, slug, name, doc")
    if not isinstance(unknown["enum_name"], str) or not ENUM_NAME_RE.match(unknown["enum_name"]):
        raise ValueError(f"invalid generic.unknown.enum_name: {unknown['enum_name']!r}")
    if not isinstance(unknown["slug"], str) or not SLUG_RE.match(unknown["slug"]):
        raise ValueError(f"invalid generic.unknown.slug: {unknown['slug']!r}")
    if not isinstance(unknown["name"], str) or not unknown["name"]:
        raise ValueError("generic.unknown.name must be non-empty")
    if not isinstance(unknown["doc"], str) or not unknown["doc"]:
        raise ValueError("generic.unknown.doc must be non-empty")

    tp_var = spec["traceparent_var"]
    if not isinstance(tp_var, str) or not ENV_VAR_RE.match(tp_var):
        raise ValueError(f"invalid traceparent_var: {tp_var!r}")

    agents = spec["agents"]
    if not isinstance(agents, list) or not agents:
        raise ValueError("agents must be a non-empty list")

    seen_slugs: set[str] = {unknown["slug"]}
    seen_enums: set[str] = {unknown["enum_name"]}
    seen_names: set[str] = {unknown["slug"]}
    known_slugs: set[str] = set()

    for idx, agent in enumerate(agents):
        ctx = f"agents[{idx}]"
        if not isinstance(agent, dict):
            raise ValueError(f"{ctx} must be an object")
        if set(agent) != {"enum_name", "slug", "name", "doc", "aliases", "session_vars"}:
            raise ValueError(f"{ctx} has unexpected keys: {sorted(agent)}")
        enum_name = agent["enum_name"]
        slug = agent["slug"]
        name = agent["name"]
        doc = agent["doc"]
        aliases = agent["aliases"]
        session_vars = agent["session_vars"]

        if not isinstance(enum_name, str) or not ENUM_NAME_RE.match(enum_name):
            raise ValueError(f"{ctx}: invalid enum_name {enum_name!r}")
        if enum_name in seen_enums:
            raise ValueError(f"{ctx}: duplicate enum_name {enum_name!r}")
        seen_enums.add(enum_name)

        if not isinstance(slug, str) or slug != slug.strip().lower() or not SLUG_RE.match(slug):
            raise ValueError(f"{ctx}: invalid slug {slug!r}")
        if slug in seen_slugs or slug in seen_names:
            raise ValueError(f"{ctx}: duplicate/colliding slug {slug!r}")
        seen_slugs.add(slug)
        seen_names.add(slug)
        known_slugs.add(slug)

        if not isinstance(name, str) or not name:
            raise ValueError(f"{ctx}: name must be non-empty string")
        if not isinstance(doc, str) or not doc:
            raise ValueError(f"{ctx}: doc must be non-empty string")

        if not isinstance(aliases, list):
            raise ValueError(f"{ctx}: aliases must be a list")
        for alias in aliases:
            if (
                not isinstance(alias, str)
                or alias != alias.strip().lower()
                or not ALIAS_RE.match(alias)
            ):
                raise ValueError(f"{ctx}: invalid alias {alias!r}")
            if alias in seen_names:
                raise ValueError(f"{ctx}: alias {alias!r} collides with another slug or alias")
            seen_names.add(alias)

        if not isinstance(session_vars, list):
            raise ValueError(f"{ctx}: session_vars must be a list")
        for s_idx, pred in enumerate(session_vars):
            validate_predicate(pred, f"{ctx}.session_vars[{s_idx}]")

    rules = spec["rules"]
    if not isinstance(rules, list) or not rules:
        raise ValueError("rules must be a non-empty list")
    for idx, rule in enumerate(rules):
        ctx = f"rules[{idx}]"
        if not isinstance(rule, dict):
            raise ValueError(f"{ctx} must be an object")
        if not {"agent", "predicate"}.issubset(rule) or not set(rule).issubset(
            {"agent", "predicate", "comment"}
        ):
            raise ValueError(f"{ctx} has invalid keys: {sorted(rule)}")
        if rule["agent"] not in known_slugs:
            raise ValueError(f"{ctx}: unknown agent slug {rule['agent']!r}")
        validate_predicate(rule["predicate"], f"{ctx}.predicate")
        if "comment" in rule and not isinstance(rule["comment"], str):
            raise ValueError(f"{ctx}.comment must be a string")

    file_signals = spec["file_signals"]
    if not isinstance(file_signals, list):
        raise ValueError("file_signals must be a list")
    for idx, fs in enumerate(file_signals):
        ctx = f"file_signals[{idx}]"
        if not isinstance(fs, dict) or set(fs) != {"path", "agent"}:
            raise ValueError(f"{ctx} must have exact keys ('path', 'agent')")
        if not isinstance(fs["path"], str) or not fs["path"]:
            raise ValueError(f"{ctx}.path must be a non-empty string")
        if fs["agent"] not in known_slugs:
            raise ValueError(f"{ctx}: unknown agent slug {fs['agent']!r}")

    refinements = spec["refinements"]
    if not isinstance(refinements, list):
        raise ValueError("refinements must be a list")
    for idx, ref in enumerate(refinements):
        ctx = f"refinements[{idx}]"
        if not isinstance(ref, dict) or set(ref) != {"from", "to", "predicate"}:
            raise ValueError(f"{ctx} must have exact keys ('from', 'to', 'predicate')")
        if ref["from"] not in known_slugs:
            raise ValueError(f"{ctx}: unknown 'from' agent slug {ref['from']!r}")
        if ref["to"] not in known_slugs:
            raise ValueError(f"{ctx}: unknown 'to' agent slug {ref['to']!r}")
        validate_predicate(ref["predicate"], f"{ctx}.predicate")

    near_misses = spec["near_misses"]
    if not isinstance(near_misses, list):
        raise ValueError("near_misses must be a list")
    for idx, nm in enumerate(near_misses):
        ctx = f"near_misses[{idx}]"
        if not isinstance(nm, dict) or set(nm) != {"when", "unless", "reason"}:
            raise ValueError(f"{ctx} must have exact keys ('when', 'unless', 'reason')")
        validate_predicate(nm["when"], f"{ctx}.when")
        validate_predicate(nm["unless"], f"{ctx}.unless")
        if not isinstance(nm["reason"], str) or not nm["reason"]:
            raise ValueError(f"{ctx}.reason must be a non-empty string")

    scrub = spec["scrub"]
    if not isinstance(scrub, dict) or set(scrub) != {"shared_ambient_vars", "conditional_removals"}:
        raise ValueError("scrub must have exact keys ('shared_ambient_vars', 'conditional_removals')")
    ambient = scrub["shared_ambient_vars"]
    if not isinstance(ambient, list) or not all(
        isinstance(v, str) and ENV_VAR_RE.match(v) for v in ambient
    ):
        raise ValueError("scrub.shared_ambient_vars must be a list of valid env var names")
    if len(set(ambient)) != len(ambient):
        raise ValueError("scrub.shared_ambient_vars contains duplicates")
    conds = scrub["conditional_removals"]
    if not isinstance(conds, list):
        raise ValueError("scrub.conditional_removals must be a list")
    for idx, cond in enumerate(conds):
        ctx = f"scrub.conditional_removals[{idx}]"
        if not isinstance(cond, dict) or set(cond) != {"var", "predicate"}:
            raise ValueError(f"{ctx} must have exact keys ('var', 'predicate')")
        if not isinstance(cond["var"], str) or not ENV_VAR_RE.match(cond["var"]):
            raise ValueError(f"{ctx}.var invalid: {cond['var']!r}")
        validate_predicate(cond["predicate"], f"{ctx}.predicate")

    return spec


def load_spec(root: Path) -> dict[str, Any]:
    """Load and validate spec/rules.json from the repository root."""
    spec_path = root / "spec" / "rules.json"
    data = json.loads(spec_path.read_text(encoding="utf-8"))
    return validate_spec(data)


def slug_to_enum(spec: dict[str, Any]) -> dict[str, str]:
    """Return mapping from canonical agent slug to PascalCase enum name."""
    mapping = {agent["slug"]: agent["enum_name"] for agent in spec["agents"]}
    unknown = spec["generic"]["unknown"]
    mapping[unknown["slug"]] = unknown["enum_name"]
    return mapping


def detection_env_vars(spec: dict[str, Any]) -> list[str]:
    """Compute the canonical list of all consulted environment variables in exact order."""
    out: list[str] = []
    for var in spec["generic"]["vars"]:
        if var not in out:
            out.append(var)
    for ref in spec["refinements"]:
        collect_predicate_vars(ref["predicate"], out)
    tp = spec["traceparent_var"]
    if tp not in out:
        out.append(tp)
    for rule in spec["rules"]:
        collect_predicate_vars(rule["predicate"], out)
    for agent in spec["agents"]:
        for pred in agent["session_vars"]:
            collect_predicate_vars(pred, out)
    return out
