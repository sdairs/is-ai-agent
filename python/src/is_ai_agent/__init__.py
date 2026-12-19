"""Detect whether the current process is being invoked by an AI coding agent."""

from __future__ import annotations

from ._detector import (
    Agent,
    DetectionReport,
    Detector,
    EnvVarSignal,
    FileSignal,
    IgnoredSignal,
    MatchedSignal,
    Signal,
    SignalKind,
    detect,
    detect_all,
    detection_env_vars,
    explain,
    impersonate_env,
    is_ai_agent,
    scrub_env,
)
from ._generated import AgentId

__version__ = "0.10.0"

__all__ = [
    "Agent",
    "AgentId",
    "DetectionReport",
    "Detector",
    "EnvVarSignal",
    "FileSignal",
    "IgnoredSignal",
    "MatchedSignal",
    "Signal",
    "SignalKind",
    "__version__",
    "detect",
    "detect_all",
    "detection_env_vars",
    "explain",
    "impersonate_env",
    "is_ai_agent",
    "scrub_env",
]
