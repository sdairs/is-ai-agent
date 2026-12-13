"""Comprehensive stdlib unittest suite for is_ai_agent."""

from __future__ import annotations

import os
import unittest
from unittest import mock

import is_ai_agent
from is_ai_agent import (
    Agent,
    AgentId,
    DetectionReport,
    Detector,
    EnvVarSignal,
    FileSignal,
    IgnoredSignal,
    MatchedSignal,
    SignalKind,
    detect,
    detect_all,
    detection_env_vars,
    explain,
    impersonate_env,
    scrub_env,
)


class TestAgentId(unittest.TestCase):
    def test_all_known_agents_round_trip(self) -> None:
        all_ids = AgentId.all()
        self.assertEqual(len(all_ids), 79)
        self.assertNotIn(AgentId.UNKNOWN, all_ids)
        for agent_id in all_ids:
            self.assertTrue(agent_id.is_known)
            self.assertEqual(agent_id, agent_id.slug)
            self.assertEqual(str(agent_id), agent_id.slug)
            self.assertTrue(agent_id.display_name)
            self.assertEqual(agent_id.aliases[0], agent_id.slug)
            self.assertEqual(AgentId.parse(agent_id.slug), agent_id)
            self.assertEqual(AgentId.parse(f"  {agent_id.slug.upper()}  "), agent_id)
            self.assertEqual(AgentId.from_generic_env(agent_id.slug), agent_id)
            self.assertEqual(AgentId.from_generic_env(f"{agent_id.slug}@1.2.3"), agent_id)
            self.assertEqual(AgentId.from_generic_env(f"{agent_id.slug}_2.0_cli"), agent_id)
            for alias in agent_id.aliases:
                self.assertEqual(AgentId.parse(alias), agent_id)
                self.assertEqual(AgentId.from_generic_env(alias), agent_id)

    def test_unknown_agent_id(self) -> None:
        self.assertFalse(AgentId.UNKNOWN.is_known)
        self.assertEqual(AgentId.UNKNOWN.slug, "unknown")
        self.assertEqual(AgentId.UNKNOWN.display_name, "AI agent")
        self.assertEqual(AgentId.UNKNOWN.aliases, ())
        self.assertFalse(AgentId.UNKNOWN.has_session_id_support)
        self.assertEqual(AgentId.parse("unknown"), AgentId.UNKNOWN)
        self.assertEqual(AgentId.parse("  UNKNOWN "), AgentId.UNKNOWN)
        self.assertIsNone(AgentId.from_generic_env("unknown"))

    def test_parse_rejects_version_suffix_and_invalid(self) -> None:
        for bad in ("", "   ", "claude-code@1.0", "claude-code_2.1.0", "not-an-agent"):
            with self.assertRaises(ValueError):
                AgentId.parse(bad)

    def test_from_generic_env_nondigit_underscore_not_mangled(self) -> None:
        self.assertIsNone(AgentId.from_generic_env("pi_worker_1"))
        self.assertIsNone(AgentId.from_generic_env("grok_build"))
        self.assertEqual(
            AgentId.from_generic_env("github_copilot_vscode_agent"),
            AgentId.GITHUB_COPILOT,
        )
        self.assertEqual(
            AgentId.from_generic_env("github_copilot_vscode_agent@1.2.3"),
            AgentId.GITHUB_COPILOT,
        )
        # Non-ASCII Kelvin sign (U+212A) must not match ASCII 'k'
        self.assertIsNone(AgentId.from_generic_env("\u212airo"))
        # Unicode superscript digit after '_' must not trigger ASCII digit rule
        self.assertIsNone(AgentId.from_generic_env("pi_\u00b2"))

    def test_session_id_support_flags(self) -> None:
        self.assertTrue(AgentId.CLAUDE_CODE.has_session_id_support)
        self.assertTrue(AgentId.CODEX.has_session_id_support)
        self.assertFalse(AgentId.VTCODE.has_session_id_support)
        self.assertFalse(AgentId.DEVIN.has_session_id_support)


class TestGenericDetection(unittest.TestCase):
    def test_empty_env(self) -> None:
        d = Detector.from_env({})
        self.assertFalse(d.is_ai_agent())
        self.assertIsNone(d.detect())
        self.assertEqual(d.detect_all(), [])
        report = d.explain()
        self.assertEqual(
            report,
            DetectionReport(primary=None, matches=(), signals=(), ignored=()),
        )

    def test_ai_agent_takes_priority_over_agent(self) -> None:
        d = Detector.from_env(
            {"AGENT": "goose", "AI_AGENT": "claude-code_2-1-284_agent"}
        )
        agent = d.detect()
        self.assertIsNotNone(agent)
        assert agent is not None
        self.assertEqual(agent.id, AgentId.CLAUDE_CODE)
        self.assertEqual(
            agent.signal,
            EnvVarSignal(name="AI_AGENT", value="claude-code_2-1-284_agent"),
        )
        self.assertEqual(str(agent.signal), "env AI_AGENT=claude-code_2-1-284_agent")

    def test_blank_and_falsy_generic_values_ignored_and_do_not_suppress(self) -> None:
        d = Detector.from_env(
            {"AI_AGENT": "  false ", "AGENT": "   ", "VTCODE": "1"}
        )
        self.assertTrue(d.is_ai_agent())
        agent = d.detect()
        assert agent is not None
        self.assertEqual(agent.id, AgentId.VTCODE)
        report = d.explain()
        self.assertEqual(len(report.ignored), 2)
        self.assertEqual(
            report.ignored[0],
            IgnoredSignal(
                name="AI_AGENT",
                value="  false ",
                reason="explicitly falsy generic value",
            ),
        )
        self.assertEqual(
            report.ignored[1],
            IgnoredSignal(name="AGENT", value="   ", reason="blank generic value"),
        )

    def test_unknown_legacy_agent_ignored_but_unknown_ai_agent_falls_back(self) -> None:
        self.assertIsNone(Detector.from_env({"AGENT": "jenkins-build-01"}).detect())
        report = Detector.from_env({"AGENT": "jenkins-build-01"}).explain()
        self.assertEqual(
            report.ignored,
            (
                IgnoredSignal(
                    name="AGENT",
                    value="jenkins-build-01",
                    reason="unrecognized legacy AGENT value",
                ),
            ),
        )

        unknown = Detector.from_env({"AI_AGENT": "some-new-agent", "AGENT": "1"}).detect()
        assert unknown is not None
        self.assertEqual(unknown.id, AgentId.UNKNOWN)
        self.assertFalse(unknown.is_known)
        self.assertEqual(
            unknown.signal, EnvVarSignal(name="AI_AGENT", value="some-new-agent")
        )

        dual_report = Detector.from_env(
            {"AI_AGENT": "some-new-agent", "AGENT": "1"}
        ).explain()
        self.assertEqual(len(dual_report.matches), 1)
        self.assertEqual(len(dual_report.signals), 2)
        self.assertEqual(dual_report.signals[0].kind, SignalKind.GENERIC_FALLBACK)
        self.assertEqual(dual_report.signals[1].kind, SignalKind.GENERIC_FALLBACK)

    def test_fallback_defers_to_tool_and_file(self) -> None:
        agent = Detector.from_env({"AGENT": "1", "OPENCODE": "1"}).detect()
        assert agent is not None
        self.assertEqual(agent.id, AgentId.OPENCODE)

        file_agent = (
            Detector.from_env({"AI_AGENT": "true"})
            .with_file_exists(lambda p: p == "/opt/.devin")
            .detect()
        )
        assert file_agent is not None
        self.assertEqual(file_agent.id, AgentId.DEVIN)
        self.assertEqual(file_agent.signal, FileSignal(path="/opt/.devin"))
        self.assertEqual(str(file_agent.signal), "file /opt/.devin")


class TestRefinementsAndPrecedence(unittest.TestCase):
    def test_cowork_refinement_via_generic_and_tool(self) -> None:
        env = {
            "AI_AGENT": "claude-code_2-1-201_agent",
            "CLAUDECODE": "1",
            "CLAUDE_CODE_IS_COWORK": "1",
            "CLAUDE_CODE_SESSION_ID": "sess-cowork",
        }
        report = Detector.from_env(env).explain()
        assert report.primary is not None
        self.assertEqual(report.primary.id, AgentId.COWORK)
        self.assertEqual(report.primary.name, "Claude Cowork")
        self.assertEqual(report.primary.session_id, "sess-cowork")
        self.assertEqual(report.primary.scoped_session_id(), "cowork:sess-cowork")
        self.assertEqual(report.signals[0].agent, AgentId.CLAUDE_CODE)
        self.assertEqual(report.signals[0].kind, SignalKind.GENERIC)
        self.assertEqual(report.signals[1].agent, AgentId.COWORK)
        self.assertEqual(report.signals[1].kind, SignalKind.REFINEMENT)

    def test_cowork_does_not_hijack_amp(self) -> None:
        env = {
            "AMP_CURRENT_THREAD_ID": "t-1",
            "CLAUDECODE": "1",
            "CLAUDE_CODE_IS_COWORK": "1",
        }
        agent = Detector.from_env(env).detect()
        assert agent is not None
        self.assertEqual(agent.id, AgentId.AMP)

    def test_untrimmed_values_preserved_for_nonblank_and_trimmed_exact(self) -> None:
        agent = Detector.from_env(
            {"CURSOR_EXTENSION_HOST_ROLE": "  agent-exec \t"}
        ).detect()
        assert agent is not None
        self.assertEqual(agent.id, AgentId.CURSOR_CLI)
        self.assertEqual(
            agent.signal,
            EnvVarSignal(
                name="CURSOR_EXTENSION_HOST_ROLE", value="  agent-exec \t"
            ),
        )

        nb_agent = Detector.from_env({"GROK_SESSION_ID": "  gs-1  "}).detect()
        assert nb_agent is not None
        self.assertEqual(nb_agent.id, AgentId.GROK_BUILD)
        self.assertEqual(
            nb_agent.signal,
            EnvVarSignal(name="GROK_SESSION_ID", value="  gs-1  "),
        )
        self.assertEqual(nb_agent.session_id, "  gs-1  ")

    def test_near_misses(self) -> None:
        env = {
            "CURSOR_TRACE_ID": "trace-1",
            "CURSOR_EXTENSION_HOST_ROLE": "ui",
            "AGENT_CONTEXT_OUT": "/tmp/a",
            "ZED_TERM": "true",
            "OPENCLAW_SHELL": "interactive",
        }
        report = Detector.from_env(env).explain()
        self.assertIsNone(report.primary)
        names = [ig.name for ig in report.ignored]
        self.assertEqual(
            names,
            [
                "CURSOR_TRACE_ID",
                "CURSOR_EXTENSION_HOST_ROLE",
                "AGENT_CONTEXT_OUT",
                "ZED_TERM",
                "OPENCLAW_SHELL",
            ],
        )

    def test_callable_env_and_no_filesystem(self) -> None:
        data = {"CLAUDECODE": "1"}
        d = Detector.from_env(data.get).with_file_exists(lambda _: True).no_filesystem()
        report = d.explain()
        assert report.primary is not None
        self.assertEqual(report.primary.id, AgentId.CLAUDE_CODE)
        self.assertEqual(len(report.matches), 1)


class TestTraceparentAndSerialization(unittest.TestCase):
    def test_valid_and_future_traceparent(self) -> None:
        tp = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
        agent = Detector.from_env({"CLAUDECODE": "1", "TRACEPARENT": tp}).detect()
        assert agent is not None
        self.assertEqual(agent.traceparent, tp)
        self.assertEqual(agent.trace_id(), "0af7651916cd43dd8448eb211c80319c")
        self.assertEqual(agent.parent_id(), "b7ad6b7169203331")
        self.assertIs(agent.trace_sampled(), True)

        unsampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00"
        agent2 = Detector.from_env({"CLAUDECODE": "1", "TRACEPARENT": unsampled}).detect()
        assert agent2 is not None
        self.assertIs(agent2.trace_sampled(), False)

        future = "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-03-extra"
        agent3 = Detector.from_env({"CLAUDECODE": "1", "TRACEPARENT": future}).detect()
        assert agent3 is not None
        self.assertEqual(agent3.trace_id(), "0af7651916cd43dd8448eb211c80319c")
        self.assertIs(agent3.trace_sampled(), True)

    def test_malformed_traceparent(self) -> None:
        for bad in (
            "garbage",
            "00-tooshort-b7ad6b7169203331-01",
            "00-00000000000000000000000000000000-b7ad6b7169203331-01",
            "00-0AF7651916CD43DD8448EB211C80319C-b7ad6b7169203331-01",
            "ff-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            "00-0af7651916cd43dd8448eb211c80319c-0000000000000000-01",
            "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra",
        ):
            agent = Detector.from_env({"CLAUDECODE": "1", "TRACEPARENT": bad}).detect()
            assert agent is not None
            self.assertEqual(agent.traceparent, bad)
            self.assertIsNone(agent.trace_id())
            self.assertIsNone(agent.parent_id())
            self.assertIsNone(agent.trace_sampled())

    def test_agent_helpers_and_to_dict(self) -> None:
        agent = Detector.from_env(
            {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "s-42"}
        ).detect()
        assert agent is not None
        self.assertTrue(agent.is_known)
        self.assertTrue(agent.is_agent(AgentId.CLAUDE_CODE))
        self.assertFalse(agent.is_agent(AgentId.CODEX))
        self.assertEqual(agent.scoped_session_id(), "claude-code:s-42")
        self.assertEqual(
            agent.to_dict(),
            {
                "id": "claude-code",
                "name": "Claude Code",
                "signal": {"type": "env", "name": "CLAUDECODE", "value": "1"},
                "session_id": "s-42",
                "traceparent": None,
            },
        )


class TestScrubImpersonateAndProcess(unittest.TestCase):
    def test_detection_env_vars_nonempty_and_unique(self) -> None:
        vars_tuple = detection_env_vars()
        self.assertIsInstance(vars_tuple, tuple)
        self.assertEqual(vars_tuple[:2], ("AI_AGENT", "AGENT"))
        self.assertIn("TRACEPARENT", vars_tuple)
        self.assertEqual(len(vars_tuple), len(set(vars_tuple)))

    def test_scrub_env_preserves_ambient_and_removes_conditional(self) -> None:
        env = {
            "PATH": "/usr/bin",
            "HOME": "/home/jules",
            "USER": "swebot",
            "CLAUDECODE": "1",
            "TRACEPARENT": "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            "PS1": "###PS1JSON###{}",
            "AWS_EXECUTION_ENV": "AWS_Lambda_nodejs22.x",
            "OR_APP_NAME": "Aider",
            "PAGER": "head -n 10000 | cat",
        }
        scrubbed = scrub_env(env)
        self.assertEqual(
            scrubbed,
            {
                "PATH": "/usr/bin",
                "HOME": "/home/jules",
                "USER": "swebot",
                "AWS_EXECUTION_ENV": "AWS_Lambda_nodejs22.x",
            },
        )
        # Original mapping is untouched
        self.assertIn("CLAUDECODE", env)

    def test_impersonate_env(self) -> None:
        env = {"PATH": "/usr/bin", "CLAUDECODE": "1", "AGENT": "goose"}
        imp = impersonate_env(AgentId.CODEX, env)
        self.assertEqual(imp, {"PATH": "/usr/bin", "AI_AGENT": "codex"})
        detected = Detector.from_env(imp).detect()
        assert detected is not None
        self.assertEqual(detected.id, AgentId.CODEX)

    def test_top_level_process_functions(self) -> None:
        with mock.patch.dict(os.environ, {"VTCODE": "1"}, clear=True):
            with mock.patch("os.path.exists", return_value=False):
                self.assertTrue(is_ai_agent.is_ai_agent())
                agent = detect()
                assert agent is not None
                self.assertEqual(agent.id, AgentId.VTCODE)
                self.assertEqual(len(detect_all()), 1)
                self.assertEqual(explain().primary, agent)
                self.assertEqual(scrub_env(), {})
                self.assertEqual(
                    impersonate_env(AgentId.CLAUDE_CODE),
                    {"AI_AGENT": "claude-code"},
                )


if __name__ == "__main__":
    unittest.main()
