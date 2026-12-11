#!/usr/bin/env python3
"""Conformance test driver for the Python is-ai-agent implementation."""

from __future__ import annotations

import json
import sys
from typing import Any, Optional

from is_ai_agent import (
    Agent,
    AgentId,
    DetectionReport,
    Detector,
    EnvVarSignal,
    FileSignal,
    IgnoredSignal,
    MatchedSignal,
    Signal,
    impersonate_env,
    scrub_env,
)


def signal_to_obj(signal: Signal) -> dict[str, Any]:
    if isinstance(signal, EnvVarSignal):
        return {"type": "env", "name": signal.name, "value": signal.value}
    if isinstance(signal, FileSignal):
        return {"type": "file", "path": signal.path}
    raise TypeError(f"Unsupported signal type: {type(signal)!r}")


def agent_to_obj(agent: Agent) -> dict[str, Any]:
    return {
        "id": agent.id.slug,
        "name": agent.name,
        "is_known": agent.is_known,
        "signal": signal_to_obj(agent.signal),
        "session_id": agent.session_id,
        "scoped_session_id": agent.scoped_session_id(),
        "traceparent": agent.traceparent,
        "trace_id": agent.trace_id(),
        "parent_id": agent.parent_id(),
        "trace_sampled": agent.trace_sampled(),
    }


def opt_agent_to_obj(agent: Optional[Agent]) -> Optional[dict[str, Any]]:
    return None if agent is None else agent_to_obj(agent)


def matched_signal_to_obj(sig: MatchedSignal) -> dict[str, Any]:
    return {
        "agent": sig.agent.slug,
        "kind": sig.kind.value,
        "signal": signal_to_obj(sig.signal),
    }


def ignored_signal_to_obj(ig: IgnoredSignal) -> dict[str, Any]:
    return {
        "name": ig.name,
        "value": ig.value,
        "reason": ig.reason,
    }


def report_to_obj(report: DetectionReport) -> dict[str, Any]:
    return {
        "primary": opt_agent_to_obj(report.primary),
        "matches": [agent_to_obj(a) for a in report.matches],
        "signals": [matched_signal_to_obj(s) for s in report.signals],
        "ignored": [ignored_signal_to_obj(i) for i in report.ignored],
    }


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    case_id = case["id"]
    kind = case["kind"]

    if kind == "explain":
        env = dict(case["env"])
        files = set(case.get("files") or ())
        detector = Detector.from_env(env).with_file_exists(files.__contains__)
        return {
            "id": case_id,
            "is_ai_agent": detector.is_ai_agent(),
            "detect": opt_agent_to_obj(detector.detect()),
            "detect_all": [agent_to_obj(a) for a in detector.detect_all()],
            "explain": report_to_obj(detector.explain()),
        }

    if kind == "parse_agent_id":
        raw = case["input"]
        try:
            agent_id = AgentId.parse(raw)
        except ValueError:
            return {"id": case_id, "ok": False, "agent_id": None}
        return {"id": case_id, "ok": True, "agent_id": agent_id.slug}

    if kind == "from_generic_env":
        raw = case["input"]
        agent_id = AgentId.from_generic_env(raw)
        return {
            "id": case_id,
            "agent_id": None if agent_id is None else agent_id.slug,
        }

    if kind == "scrub_env":
        env = dict(case["env"])
        impersonate = case.get("impersonate")
        if impersonate is None:
            out = scrub_env(env)
        elif isinstance(impersonate, str):
            out = impersonate_env(AgentId.parse(impersonate), env)
        else:
            raise ValueError(f"Unexpected impersonate value: {impersonate!r}")
        return {
            "id": case_id,
            "env": dict(sorted(out.items())),
        }

    raise ValueError(f"Unknown conformance case kind: {kind!r}")


def render_agents() -> list[dict[str, Any]]:
    return [
        {
            "id": agent_id.slug,
            "name": agent_id.display_name,
            "aliases": list(agent_id.aliases),
            "has_session_id": agent_id.has_session_id_support,
        }
        for agent_id in AgentId.all()
    ]


def main() -> int:
    payload = json.loads(sys.stdin.read())
    list_agents = bool(payload.get("list_agents", False))
    cases = payload.get("cases") or []
    output = {
        "agents": render_agents() if list_agents else [],
        "results": [run_case(case) for case in cases],
    }
    sys.stdout.write(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
    sys.stdout.write("\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
