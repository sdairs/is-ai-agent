"""Core AI agent detection engine and public data models."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Literal, Mapping, Optional, Tuple, Union

from ._generated import (
    AGENT_META,
    DETECTION_ENV_VARS,
    FALSY_VALUES,
    FILE_SIGNALS,
    GENERIC_VARS,
    NEAR_MISSES,
    REFINEMENTS,
    RULES,
    SCRUB_CONDITIONAL_REMOVALS,
    SHARED_AMBIENT_VARS,
    TRACEPARENT_VAR,
    TRUTHY_VALUES,
    AgentId,
    Predicate,
    _ascii_lower,
    _classify_generic_value,
)

EnvLookup = Callable[[str], Optional[str]]
FileExists = Callable[[str], bool]

_SHARED_AMBIENT_SET = frozenset(SHARED_AMBIENT_VARS)
_FALSY_SET = frozenset(FALSY_VALUES)
_TRUTHY_SET = frozenset(TRUTHY_VALUES)


def _no_files(_path: str) -> bool:
    return False


def _is_lower_hex(value: str, expected_len: int) -> bool:
    if len(value) != expected_len:
        return False
    for ch in value:
        if not (("0" <= ch <= "9") or ("a" <= ch <= "f")):
            return False
    return True


def _parse_traceparent(raw: str) -> Optional[Tuple[str, str, int]]:
    """Parse a W3C Trace Context traceparent string into (trace_id, parent_id, flags)."""
    parts = raw.split("-")
    if len(parts) < 4:
        return None
    version, trace_id, parent_id, flags_str = parts[0], parts[1], parts[2], parts[3]
    if version == "00" and len(parts) > 4:
        return None
    if not (
        _is_lower_hex(version, 2)
        and version != "ff"
        and _is_lower_hex(trace_id, 32)
        and any(ch != "0" for ch in trace_id)
        and _is_lower_hex(parent_id, 16)
        and any(ch != "0" for ch in parent_id)
        and _is_lower_hex(flags_str, 2)
    ):
        return None
    return (trace_id, parent_id, int(flags_str, 16))


def _nonempty(value: Optional[str]) -> Optional[str]:
    if value is None or value == "":
        return None
    return value


def _nonblank(value: Optional[str]) -> Optional[str]:
    if value is None or value.strip() == "":
        return None
    return value


def _is_falsy(value: str) -> bool:
    return _ascii_lower(value.strip()) in _FALSY_SET


def _is_truthy(value: str) -> bool:
    return _ascii_lower(value.strip()) in _TRUTHY_SET


def _generic_value(value: Optional[str]) -> Optional[str]:
    nb = _nonblank(value)
    if nb is None or _is_falsy(nb):
        return None
    return nb


def _read_predicate(pred: Predicate, env: EnvLookup) -> Optional[Tuple[str, str]]:
    op = pred[0]
    if op == "nonempty":
        name = pred[1]
        val = _nonempty(env(name))  # type: ignore[arg-type]
        return (name, val) if val is not None else None  # type: ignore[return-value]
    if op == "nonblank":
        name = pred[1]
        val = _nonblank(env(name))  # type: ignore[arg-type]
        return (name, val) if val is not None else None  # type: ignore[return-value]
    if op == "exact":
        name, expected = pred[1], pred[2]  # type: ignore[misc]
        val = env(name)  # type: ignore[arg-type]
        return (name, val) if val is not None and val == expected else None  # type: ignore[return-value]
    if op == "trimmed_exact":
        name, expected = pred[1], pred[2]  # type: ignore[misc]
        val = _nonempty(env(name))  # type: ignore[arg-type]
        return (name, val) if val is not None and val.strip() == expected else None  # type: ignore[return-value]
    if op == "contains":
        name, needle = pred[1], pred[2]  # type: ignore[misc]
        val = _nonempty(env(name))  # type: ignore[arg-type]
        return (name, val) if val is not None and needle in val else None  # type: ignore[return-value]
    if op == "all":
        children = pred[1]
        if not children:
            return None
        first = _read_predicate(children[0], env)  # type: ignore[index]
        if first is None:
            return None
        for child in children[1:]:  # type: ignore[index]
            if _read_predicate(child, env) is None:
                return None
        return first
    raise ValueError(f"Unsupported predicate op: {op!r}")


def _refine_agent(
    agent_id: AgentId, env: EnvLookup
) -> Tuple[AgentId, Optional[Tuple[str, str]]]:
    for from_id, to_id, pred in REFINEMENTS:
        if agent_id is from_id:
            matched = _read_predicate(pred, env)
            if matched is not None:
                return (to_id, matched)
    return (agent_id, None)


def _session_id_for(agent_id: AgentId, env: EnvLookup) -> Optional[str]:
    for pred in AGENT_META[agent_id].session_rules:
        matched = _read_predicate(pred, env)
        if matched is not None:
            return matched[1]
    return None


class SignalKind(str, Enum):
    """Classification of how a signal contributed to a ``DetectionReport``."""

    GENERIC = "generic"
    REFINEMENT = "refinement"
    TOOL_ENV = "tool_env"
    FILE = "file"
    GENERIC_FALLBACK = "generic_fallback"

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class EnvVarSignal:
    """An environment variable that matched a detection rule."""

    name: str
    value: str
    type: Literal["env"] = "env"

    def __str__(self) -> str:
        return f"env {self.name}={self.value}"

    def to_dict(self) -> dict[str, str]:
        return {"type": self.type, "name": self.name, "value": self.value}


@dataclass(frozen=True)
class FileSignal:
    """A filesystem marker that existed during detection."""

    path: str
    type: Literal["file"] = "file"

    def __str__(self) -> str:
        return f"file {self.path}"

    def to_dict(self) -> dict[str, str]:
        return {"type": self.type, "path": self.path}


Signal = Union[EnvVarSignal, FileSignal]


@dataclass(frozen=True)
class Agent:
    """A detected AI agent and the signal that revealed it."""

    id: AgentId
    name: str
    signal: Signal
    session_id: Optional[str] = None
    traceparent: Optional[str] = None

    @property
    def is_known(self) -> bool:
        """True if this agent has a specific known identity (not ``AgentId.UNKNOWN``)."""
        return self.id.is_known

    def is_agent(self, agent_id: AgentId) -> bool:
        """Return True if this agent's ``id`` matches ``agent_id``."""
        return self.id == agent_id

    def scoped_session_id(self) -> Optional[str]:
        """Return ``"<slug>:<session_id>"`` when a session ID is present, else ``None``."""
        if self.session_id is None:
            return None
        return f"{self.id.slug}:{self.session_id}"

    def trace_id(self) -> Optional[str]:
        """Return the 32-hex-digit W3C trace-id from ``traceparent``, or ``None``."""
        if self.traceparent is None:
            return None
        parsed = _parse_traceparent(self.traceparent)
        return parsed[0] if parsed is not None else None

    def parent_id(self) -> Optional[str]:
        """Return the 16-hex-digit W3C parent-id from ``traceparent``, or ``None``."""
        if self.traceparent is None:
            return None
        parsed = _parse_traceparent(self.traceparent)
        return parsed[1] if parsed is not None else None

    def trace_sampled(self) -> Optional[bool]:
        """Return whether the W3C Trace Context sampled flag (bit 0) is set, or ``None``."""
        if self.traceparent is None:
            return None
        parsed = _parse_traceparent(self.traceparent)
        return (parsed[2] & 0x01) != 0 if parsed is not None else None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation of this agent."""
        return {
            "id": self.id.slug,
            "name": self.name,
            "signal": self.signal.to_dict(),
            "session_id": self.session_id,
            "traceparent": self.traceparent,
        }


@dataclass(frozen=True)
class MatchedSignal:
    """A single matching signal captured during ``explain()``."""

    agent: AgentId
    signal: Signal
    kind: SignalKind

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent.slug,
            "signal": self.signal.to_dict(),
            "kind": self.kind.value,
        }


@dataclass(frozen=True)
class IgnoredSignal:
    """A notable environment variable that was inspected and intentionally ignored."""

    name: str
    value: str
    reason: str

    def to_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "value": self.value,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class DetectionReport:
    """Full diagnostic output from ``explain()``."""

    primary: Optional[Agent]
    matches: Tuple[Agent, ...]
    signals: Tuple[MatchedSignal, ...]
    ignored: Tuple[IgnoredSignal, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "primary": self.primary.to_dict() if self.primary is not None else None,
            "matches": [m.to_dict() for m in self.matches],
            "signals": [s.to_dict() for s in self.signals],
            "ignored": [i.to_dict() for i in self.ignored],
        }


def _build_agent(agent_id: AgentId, signal: Signal, env: EnvLookup) -> Agent:
    refined_id, _ = _refine_agent(agent_id, env)
    return Agent(
        id=refined_id,
        name=refined_id.display_name,
        signal=signal,
        session_id=_session_id_for(refined_id, env),
        traceparent=_nonblank(env(TRACEPARENT_VAR)),
    )


def _is_ai_agent_with(env: EnvLookup, file_exists: FileExists) -> bool:
    for var in GENERIC_VARS:
        value = _generic_value(env(var))
        if value is not None:
            agent_id = _classify_generic_value(value)
            if agent_id.is_known or var == "AI_AGENT" or _is_truthy(value):
                return True
    for pred, _ in RULES:
        if _read_predicate(pred, env) is not None:
            return True
    for path, _ in FILE_SIGNALS:
        if file_exists(path):
            return True
    return False


def _detect_with(env: EnvLookup, file_exists: FileExists) -> Optional[Agent]:
    generic_fallback: Optional[Agent] = None
    for var in GENERIC_VARS:
        value = _generic_value(env(var))
        if value is not None:
            agent_id = _classify_generic_value(value)
            if not agent_id.is_known and var == "AGENT" and not _is_truthy(value):
                continue
            agent = _build_agent(agent_id, EnvVarSignal(name=var, value=value), env)
            if agent_id.is_known:
                return agent
            if generic_fallback is None:
                generic_fallback = agent

    for pred, agent_id in RULES:
        matched = _read_predicate(pred, env)
        if matched is not None:
            return _build_agent(agent_id, EnvVarSignal(name=matched[0], value=matched[1]), env)

    for path, agent_id in FILE_SIGNALS:
        if file_exists(path):
            return _build_agent(agent_id, FileSignal(path=path), env)

    return generic_fallback


def _explain_with(env: EnvLookup, file_exists: FileExists) -> DetectionReport:
    matches: list[Agent] = []
    seen_ids: set[AgentId] = set()
    signals: list[MatchedSignal] = []
    ignored: list[IgnoredSignal] = []
    fallbacks: list[Tuple[Agent, MatchedSignal]] = []

    def push_agent(agent_id: AgentId, signal: Signal, kind: SignalKind) -> None:
        refined_id, refinement_sig = _refine_agent(agent_id, env)
        refined = Agent(
            id=refined_id,
            name=refined_id.display_name,
            signal=signal,
            session_id=_session_id_for(refined_id, env),
            traceparent=_nonblank(env(TRACEPARENT_VAR)),
        )
        signals.append(MatchedSignal(agent=agent_id, signal=signal, kind=kind))
        if refinement_sig is not None:
            signals.append(
                MatchedSignal(
                    agent=refined_id,
                    signal=EnvVarSignal(name=refinement_sig[0], value=refinement_sig[1]),
                    kind=SignalKind.REFINEMENT,
                )
            )
        if refined.id not in seen_ids:
            seen_ids.add(refined.id)
            matches.append(refined)

    # 1. Generic AI_AGENT / AGENT
    for var in GENERIC_VARS:
        raw = env(var)
        if raw is None:
            continue
        if raw.strip() == "":
            ignored.append(IgnoredSignal(name=var, value=raw, reason="blank generic value"))
            continue
        if _is_falsy(raw):
            ignored.append(
                IgnoredSignal(name=var, value=raw, reason="explicitly falsy generic value")
            )
            continue
        agent_id = _classify_generic_value(raw)
        if agent_id.is_known:
            push_agent(agent_id, EnvVarSignal(name=var, value=raw), SignalKind.GENERIC)
        elif var == "AGENT" and not _is_truthy(raw):
            ignored.append(
                IgnoredSignal(name=var, value=raw, reason="unrecognized legacy AGENT value")
            )
        else:
            sig = EnvVarSignal(name=var, value=raw)
            agent = _build_agent(AgentId.UNKNOWN, sig, env)
            fallbacks.append(
                (
                    agent,
                    MatchedSignal(
                        agent=AgentId.UNKNOWN,
                        signal=sig,
                        kind=SignalKind.GENERIC_FALLBACK,
                    ),
                )
            )

    # 2. Declarative tool rules
    for pred, agent_id in RULES:
        matched = _read_predicate(pred, env)
        if matched is not None:
            push_agent(
                agent_id,
                EnvVarSignal(name=matched[0], value=matched[1]),
                SignalKind.TOOL_ENV,
            )

    # 3. Filesystem markers
    for path, agent_id in FILE_SIGNALS:
        if file_exists(path):
            push_agent(agent_id, FileSignal(path=path), SignalKind.FILE)

    # 4. Generic fallbacks (only become primary when no specific rule matched)
    for agent, sig in fallbacks:
        signals.append(sig)
        if not matches:
            matches.append(agent)

    # 5. Near-miss diagnostics for guarded / compound rules
    for when_pred, unless_pred, reason in NEAR_MISSES:
        matched = _read_predicate(when_pred, env)
        if matched is not None and _read_predicate(unless_pred, env) is None:
            ignored.append(IgnoredSignal(name=matched[0], value=matched[1], reason=reason))

    primary = matches[0] if matches else None
    return DetectionReport(
        primary=primary,
        matches=tuple(matches),
        signals=tuple(signals),
        ignored=tuple(ignored),
    )


class Detector:
    """Configurable detector for live processes, captured env mappings, or sandboxes."""

    __slots__ = ("_env", "_file_exists")

    def __init__(self, env: EnvLookup, file_exists: FileExists = _no_files) -> None:
        self._env = env
        self._file_exists = file_exists

    @classmethod
    def process(cls) -> Detector:
        """Create a detector inspecting the live process environment and filesystem."""
        return cls(os.environ.get, os.path.exists)

    @classmethod
    def from_env(cls, env: Union[Mapping[str, str], EnvLookup]) -> Detector:
        """Create a detector backed by ``env`` with filesystem checks disabled."""
        lookup: EnvLookup = env if callable(env) else env.get
        return cls(lookup, _no_files)

    def no_filesystem(self) -> Detector:
        """Return a new detector with filesystem marker checks disabled."""
        return Detector(self._env, _no_files)

    def with_file_exists(self, fn: FileExists) -> Detector:
        """Return a new detector using ``fn`` for filesystem marker checks."""
        return Detector(self._env, fn)

    def is_ai_agent(self) -> bool:
        """Return True if any AI agent signal is present."""
        return _is_ai_agent_with(self._env, self._file_exists)

    def detect(self) -> Optional[Agent]:
        """Detect the primary AI agent, if any."""
        return _detect_with(self._env, self._file_exists)

    def detect_all(self) -> list[Agent]:
        """Detect all distinct AI agents present, in priority order."""
        return list(_explain_with(self._env, self._file_exists).matches)

    def explain(self) -> DetectionReport:
        """Run full diagnostic detection, including secondary signals and near-misses."""
        return _explain_with(self._env, self._file_exists)


def is_ai_agent() -> bool:
    """Return True if any AI agent signal is present in the live process."""
    return Detector.process().is_ai_agent()


def detect() -> Optional[Agent]:
    """Detect the primary AI agent in the live process, if any."""
    return Detector.process().detect()


def detect_all() -> list[Agent]:
    """Detect all distinct AI agents present in the live process, in priority order."""
    return Detector.process().detect_all()


def explain() -> DetectionReport:
    """Run full diagnostic detection on the live process."""
    return Detector.process().explain()


def detection_env_vars() -> Tuple[str, ...]:
    """Return all environment variable names consulted during detection."""
    return DETECTION_ENV_VARS


def scrub_env(env: Optional[Mapping[str, str]] = None) -> dict[str, str]:
    """Return a copy of ``env`` (defaulting to ``os.environ``) with agent markers removed."""
    source: Mapping[str, str] = os.environ if env is None else env
    out = dict(source)
    for var in DETECTION_ENV_VARS:
        if var not in _SHARED_AMBIENT_SET:
            out.pop(var, None)
    lookup = source.get
    for var, pred in SCRUB_CONDITIONAL_REMOVALS:
        if _read_predicate(pred, lookup) is not None:
            out.pop(var, None)
    return out


def impersonate_env(
    agent_id: AgentId,
    env: Optional[Mapping[str, str]] = None,
) -> dict[str, str]:
    """Scrub inherited agent markers from ``env`` and set ``AI_AGENT`` to ``agent_id.slug``."""
    out = scrub_env(env)
    out[GENERIC_VARS[0]] = agent_id.slug
    return out
