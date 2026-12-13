#nullable enable

using System;
using System.Collections.Generic;
using System.Diagnostics;
using IsAiAgent;

namespace IsAiAgent.Tests
{
    internal static class Program
    {
        private static int _passed;
        private static int _failed;

        public static int Main()
        {
            Run("AgentIds_All_Contains79KnownAgents", TestAgentIdsAll);
            Run("AgentIds_Parse_And_TryParse", TestAgentIdsParse);
            Run("AgentIds_FromGenericEnv_ThreeStages", TestFromGenericEnv);
            Run("Signal_Equality_And_Formatting", TestSignalEquality);
            Run("Agent_Equality_And_Helpers", TestAgentHelpers);
            Run("Traceparent_Valid_And_Invalid", TestTraceparent);
            Run("Detector_EmptyEnv_ReturnsNull", TestEmptyEnv);
            Run("Detector_GenericPrecedence_And_Fallbacks", TestGenericPrecedence);
            Run("Detector_BlankAndFalsyGenericValues", TestBlankAndFalsyGenericValues);
            Run("Detector_CoworkRefinement", TestCoworkRefinement);
            Run("Detector_ToolPrecedence_And_CompoundRules", TestToolPrecedenceAndCompound);
            Run("Detector_FilesystemSignals", TestFilesystemSignals);
            Run("Detector_NearMissDiagnostics", TestNearMissDiagnostics);
            Run("Detector_SessionIds_And_ScopedSessionIds", TestSessionIds);
            Run("Detector_FromLookupDelegate", TestFromLookupDelegate);
            Run("Detector_NoFilesystem_DisablesCheck", TestNoFilesystem);
            Run("AgentDetector_ScrubEnv_And_ImpersonateEnv", TestScrubAndImpersonateEnv);
            Run("AgentDetector_Scrub_And_Impersonate_ProcessStartInfo", TestProcessStartInfoScrubAndImpersonate);
            Run("AgentDetector_DetectionEnvVars_CompleteAndOrdered", TestDetectionEnvVars);
            Run("SignalKind_WireNames", TestSignalKindWireNames);
            Run("UntrimmedValues_PreservedForNonblankAndTrimmedExact", TestUntrimmedValuePreservation);
            Run("AsciiCaseInsensitivity_Strict", TestAsciiCaseInsensitivity);
            Run("Detector_Process_DoesNotThrow", TestProcessDetector);

            Console.WriteLine();
            Console.WriteLine($"IsAiAgent.Tests: {_passed} passed, {_failed} failed.");
            return _failed == 0 ? 0 : 1;
        }

        private static void Run(string name, Action test)
        {
            try
            {
                test();
                _passed++;
                Console.WriteLine($"  PASS  {name}");
            }
            catch (Exception ex)
            {
                _failed++;
                Console.Error.WriteLine($"  FAIL  {name}: {ex.Message}");
            }
        }

        private static void Assert(bool condition, string message)
        {
            if (!condition)
            {
                throw new InvalidOperationException(message);
            }
        }

        private static void AssertEqual<T>(T expected, T actual, string? context = null)
        {
            if (!EqualityComparer<T>.Default.Equals(expected, actual))
            {
                string prefix = context is not null ? $"{context}: " : string.Empty;
                throw new InvalidOperationException($"{prefix}expected <{expected}>, got <{actual}>");
            }
        }

        private static Dictionary<string, string> Env(params (string Key, string Value)[] entries)
        {
            var dict = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var (key, value) in entries)
            {
                dict[key] = value;
            }
            return dict;
        }

        private static void TestAgentIdsAll()
        {
            AssertEqual(79, AgentIds.All.Count, "AgentIds.All.Count");
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (AgentId id in AgentIds.All)
            {
                Assert(id.IsKnown(), $"{id} should be known");
                string slug = id.ToSlug();
                Assert(seen.Add(slug), $"Duplicate slug {slug}");
                Assert(id.GetDisplayName().Length > 0, $"Empty display name for {id}");
                IReadOnlyList<string> aliases = id.GetAliases();
                Assert(aliases.Count >= 1, $"Expected at least canonical slug in aliases for {id}");
                AssertEqual(slug, aliases[0], $"First alias for {id}");
                AssertEqual(id, AgentIds.Parse(slug), $"Round-trip Parse({slug})");
                AssertEqual(id, AgentIds.FromGenericEnv(slug), $"Round-trip FromGenericEnv({slug})");
            }

            Assert(!AgentId.Unknown.IsKnown(), "Unknown must not be known");
            AssertEqual("unknown", AgentId.Unknown.ToSlug());
            AssertEqual("AI agent", AgentId.Unknown.GetDisplayName());
            AssertEqual(0, AgentId.Unknown.GetAliases().Count);
            Assert(!AgentId.Unknown.HasSessionIdSupport(), "Unknown has no session support");
            Assert(AgentId.ClaudeCode.HasSessionIdSupport(), "ClaudeCode has session support");
            Assert(!AgentId.GeminiCli.HasSessionIdSupport(), "GeminiCli has no session support");
        }

        private static void TestAgentIdsParse()
        {
            AssertEqual(AgentId.ClaudeCode, AgentIds.Parse("claude-code"));
            AssertEqual(AgentId.ClaudeCode, AgentIds.Parse("  CLAUDE  "));
            AssertEqual(AgentId.GitHubCopilot, AgentIds.Parse("github_copilot_vscode_agent"));
            AssertEqual(AgentId.Unknown, AgentIds.Parse("unknown"));
            AssertEqual(AgentId.Unknown, AgentIds.Parse("  UNKNOWN "));

            Assert(!AgentIds.TryParse(null, out _), "null should not parse");
            Assert(!AgentIds.TryParse("", out _), "empty should not parse");
            Assert(!AgentIds.TryParse("goose@1.2.3", out _), "Parse must not strip @version");
            Assert(!AgentIds.TryParse("claude-code_2-1-0_agent", out _), "Parse must not strip _version");
            Assert(!AgentIds.TryParse("not-an-agent", out _), "invalid slug should not parse");

            bool threwNull = false;
            try
            {
                AgentIds.Parse(null!);
            }
            catch (ArgumentNullException)
            {
                threwNull = true;
            }
            Assert(threwNull, "Parse(null) should throw ArgumentNullException");

            bool threwFormat = false;
            try
            {
                AgentIds.Parse("definitely-unknown-slug");
            }
            catch (FormatException)
            {
                threwFormat = true;
            }
            Assert(threwFormat, "Parse(invalid) should throw FormatException");
        }

        private static void TestFromGenericEnv()
        {
            AssertEqual((AgentId?)null, AgentIds.FromGenericEnv(null));
            AssertEqual((AgentId?)null, AgentIds.FromGenericEnv(""));
            AssertEqual((AgentId?)AgentId.Goose, AgentIds.FromGenericEnv("goose@1.2.3"));
            AssertEqual((AgentId?)AgentId.Devin, AgentIds.FromGenericEnv("devin_3000-11-1_agent"));
            AssertEqual((AgentId?)AgentId.GitHubCopilot, AgentIds.FromGenericEnv("github_copilot_vscode_agent"));
            AssertEqual((AgentId?)AgentId.GitHubCopilot, AgentIds.FromGenericEnv("github_copilot_vscode_agent@1.2.3"));
            AssertEqual((AgentId?)null, AgentIds.FromGenericEnv("pi_worker_1"));
            AssertEqual((AgentId?)null, AgentIds.FromGenericEnv("grok_build"));
            AssertEqual((AgentId?)null, AgentIds.FromGenericEnv("1"));
        }

        private static void TestSignalEquality()
        {
            Signal e1 = new EnvVarSignal("CLAUDECODE", "1");
            Signal e2 = new EnvVarSignal("CLAUDECODE", "1");
            Signal e3 = new EnvVarSignal("CLAUDECODE", "2");
            Signal f1 = new FileSignal("/opt/.devin");
            Signal f2 = new FileSignal("/opt/.devin");

            Assert(e1 == e2, "EnvVarSignal == should be true");
            Assert(e1 != e3, "EnvVarSignal != should be true");
            Assert(e1 != f1, "EnvVarSignal != FileSignal");
            Assert(f1 == f2, "FileSignal == should be true");
            AssertEqual(e1.GetHashCode(), e2.GetHashCode());
            AssertEqual(f1.GetHashCode(), f2.GetHashCode());
            AssertEqual("env CLAUDECODE=1", e1.ToString());
            AssertEqual("file /opt/.devin", f1.ToString());
        }

        private static void TestAgentHelpers()
        {
            var a1 = new Agent(
                AgentId.ClaudeCode,
                "Claude Code",
                new EnvVarSignal("CLAUDECODE", "1"),
                "sess-42",
                "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01");
            var a2 = new Agent(
                AgentId.ClaudeCode,
                "Claude Code",
                new EnvVarSignal("CLAUDECODE", "1"),
                "sess-42",
                "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01");

            Assert(a1 == a2, "Agent value equality");
            AssertEqual(a1.GetHashCode(), a2.GetHashCode());
            Assert(a1.IsKnown, "IsKnown");
            Assert(a1.Is(AgentId.ClaudeCode), "Is(ClaudeCode)");
            Assert(!a1.Is(AgentId.Cursor), "!Is(Cursor)");
            AssertEqual("claude-code:sess-42", a1.ScopedSessionId);
            AssertEqual("0af7651916cd43dd8448eb211c80319c", a1.TraceId);
            AssertEqual("b7ad6b7169203331", a1.ParentId);
            AssertEqual((bool?)true, a1.TraceSampled);
        }

        private static void TestTraceparent()
        {
            string validSampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01";
            string validUnsampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00";
            string futureVersion = "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-03-extra-field";

            Agent? a = Detector.FromEnv(Env(("CLAUDECODE", "1"), ("TRACEPARENT", validSampled))).Detect();
            Assert(a is not null, "expected agent");
            AssertEqual(validSampled, a!.Traceparent);
            AssertEqual("0af7651916cd43dd8448eb211c80319c", a.TraceId);
            AssertEqual("b7ad6b7169203331", a.ParentId);
            AssertEqual((bool?)true, a.TraceSampled);

            Agent? unsampled = Detector.FromEnv(Env(("CLAUDECODE", "1"), ("TRACEPARENT", validUnsampled))).Detect();
            AssertEqual((bool?)false, unsampled!.TraceSampled);

            Agent? future = Detector.FromEnv(Env(("CLAUDECODE", "1"), ("TRACEPARENT", futureVersion))).Detect();
            AssertEqual("0af7651916cd43dd8448eb211c80319c", future!.TraceId);
            AssertEqual((bool?)true, future.TraceSampled);

            Agent? blank = Detector.FromEnv(Env(("CLAUDECODE", "1"), ("TRACEPARENT", "  \t "))).Detect();
            AssertEqual((string?)null, blank!.Traceparent);

            string[] malformed =
            {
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
            };
            foreach (string bad in malformed)
            {
                Agent? badAgent = Detector.FromEnv(Env(("CLAUDECODE", "1"), ("TRACEPARENT", bad))).Detect();
                AssertEqual(bad, badAgent!.Traceparent, $"raw traceparent preserved for {bad}");
                AssertEqual((string?)null, badAgent.TraceId, $"TraceId null for {bad}");
                AssertEqual((string?)null, badAgent.ParentId, $"ParentId null for {bad}");
                AssertEqual((bool?)null, badAgent.TraceSampled, $"TraceSampled null for {bad}");
            }
        }

        private static void TestEmptyEnv()
        {
            Detector d = Detector.FromEnv(Env());
            Assert(!d.IsAiAgent(), "Empty env should not detect");
            AssertEqual((Agent?)null, d.Detect());
            AssertEqual(0, d.DetectAll().Count);
            DetectionReport report = d.Explain();
            AssertEqual((Agent?)null, report.Primary);
            AssertEqual(0, report.Matches.Count);
            AssertEqual(0, report.Signals.Count);
            AssertEqual(0, report.Ignored.Count);
        }

        private static void TestGenericPrecedence()
        {
            // AI_AGENT outranks AGENT
            Agent? a1 = Detector.FromEnv(Env(("AGENT", "goose"), ("AI_AGENT", "claude-code_2-1-284_agent"))).Detect();
            AssertEqual(AgentId.ClaudeCode, a1!.Id);

            // Known AGENT outranks unknown AI_AGENT
            Agent? a2 = Detector.FromEnv(Env(("AGENT", "hermes"), ("AI_AGENT", "inner-unknown"))).Detect();
            AssertEqual(AgentId.Hermes, a2!.Id);

            // Dual fallbacks deduplicate matches but keep both signals
            DetectionReport r = Detector.FromEnv(Env(("AI_AGENT", "foo"), ("AGENT", "1"))).Explain();
            AssertEqual(AgentId.Unknown, r.Primary!.Id);
            AssertEqual(new EnvVarSignal("AI_AGENT", "foo"), r.Primary.Signal);
            AssertEqual(1, r.Matches.Count);
            AssertEqual(2, r.Signals.Count);
            AssertEqual(SignalKind.GenericFallback, r.Signals[0].Kind);
            AssertEqual(SignalKind.GenericFallback, r.Signals[1].Kind);

            // Fallback defers to tool rule
            Agent? a3 = Detector.FromEnv(Env(("AI_AGENT", "unknown-harness"), ("AGENT", "1"), ("OPENCODE", "1"))).Detect();
            AssertEqual(AgentId.OpenCode, a3!.Id);
        }

        private static void TestBlankAndFalsyGenericValues()
        {
            DetectionReport r = Detector.FromEnv(Env(("AI_AGENT", "  FALSE "), ("AGENT", "  "), ("VTCODE", "1"))).Explain();
            AssertEqual(AgentId.VTCode, r.Primary!.Id);
            AssertEqual(2, r.Ignored.Count);
            AssertEqual("explicitly falsy generic value", r.Ignored[0].Reason);
            AssertEqual("blank generic value", r.Ignored[1].Reason);

            DetectionReport r2 = Detector.FromEnv(Env(("AGENT", "jenkins-01"))).Explain();
            AssertEqual((Agent?)null, r2.Primary);
            AssertEqual(1, r2.Ignored.Count);
            AssertEqual("unrecognized legacy AGENT value", r2.Ignored[0].Reason);
        }

        private static void TestCoworkRefinement()
        {
            DetectionReport r = Detector.FromEnv(Env(
                ("AI_AGENT", "claude-code_2-1-201_agent"),
                ("CLAUDE_CODE_IS_COWORK", "1"),
                ("CLAUDE_CODE_SESSION_ID", "cw-s1"))).Explain();
            AssertEqual(AgentId.Cowork, r.Primary!.Id);
            AssertEqual("cw-s1", r.Primary.SessionId);
            AssertEqual("cowork:cw-s1", r.Primary.ScopedSessionId);
            Assert(r.Signals.Count >= 2, "Expected generic + refinement signals");
            AssertEqual(AgentId.ClaudeCode, r.Signals[0].Agent);
            AssertEqual(SignalKind.Generic, r.Signals[0].Kind);
            AssertEqual(AgentId.Cowork, r.Signals[1].Agent);
            AssertEqual(SignalKind.Refinement, r.Signals[1].Kind);

            // Cowork must not hijack Amp
            Agent? amp = Detector.FromEnv(Env(
                ("AMP_CURRENT_THREAD_ID", "t-1"),
                ("CLAUDECODE", "1"),
                ("CLAUDE_CODE_IS_COWORK", "1"))).Detect();
            AssertEqual(AgentId.Amp, amp!.Id);
        }

        private static void TestToolPrecedenceAndCompound()
        {
            Agent? amp = Detector.FromEnv(Env(("AMP_CURRENT_THREAD_ID", "t-1"), ("CLAUDECODE", "1"))).Detect();
            AssertEqual(AgentId.Amp, amp!.Id);

            Agent? qwen = Detector.FromEnv(Env(("QWEN_CODE", "1"), ("GEMINI_CLI", "1"))).Detect();
            AssertEqual(AgentId.QwenCode, qwen!.Id);

            Agent? zed = Detector.FromEnv(Env(("ZED_TERM", "true"), ("PAGER", ""), ("GIT_PAGER", "cat"))).Detect();
            AssertEqual(AgentId.Zed, zed!.Id);

            Agent? zedMissingPager = Detector.FromEnv(Env(("ZED_TERM", "true"), ("GIT_PAGER", "cat"))).Detect();
            AssertEqual((Agent?)null, zedMissingPager);
        }

        private static void TestFilesystemSignals()
        {
            Detector d = Detector.FromEnv(Env()).WithFileExists(p => p == "/opt/.devin");
            Assert(d.IsAiAgent(), "Devin file signal should trigger IsAiAgent");
            Agent? devin = d.Detect();
            AssertEqual(AgentId.Devin, devin!.Id);
            AssertEqual(new FileSignal("/opt/.devin"), devin.Signal);
        }

        private static void TestNearMissDiagnostics()
        {
            DetectionReport r1 = Detector.FromEnv(Env(("CURSOR_TRACE_ID", "abc123"))).Explain();
            AssertEqual((Agent?)null, r1.Primary);
            AssertEqual(1, r1.Ignored.Count);
            AssertEqual("CURSOR_TRACE_ID", r1.Ignored[0].Name);

            DetectionReport r2 = Detector.FromEnv(Env(("CURSOR_EXTENSION_HOST_ROLE", "ui"))).Explain();
            AssertEqual((Agent?)null, r2.Primary);
            AssertEqual(1, r2.Ignored.Count);
            AssertEqual("CURSOR_EXTENSION_HOST_ROLE", r2.Ignored[0].Name);

            DetectionReport r3 = Detector.FromEnv(Env(("AGENT_CONTEXT_OUT", "/tmp/a"))).Explain();
            AssertEqual(1, r3.Ignored.Count);
            AssertEqual("AGENT_CONTEXT_OUT", r3.Ignored[0].Name);

            DetectionReport r4 = Detector.FromEnv(Env(("AGENT_DISPLAY_OUT", "/tmp/b"))).Explain();
            AssertEqual(1, r4.Ignored.Count);
            AssertEqual("AGENT_DISPLAY_OUT", r4.Ignored[0].Name);

            DetectionReport r5 = Detector.FromEnv(Env(("ZED_TERM", "true"))).Explain();
            AssertEqual(1, r5.Ignored.Count);
            AssertEqual("ZED_TERM", r5.Ignored[0].Name);

            DetectionReport r6 = Detector.FromEnv(Env(("OPENCLAW_SHELL", "interactive"))).Explain();
            AssertEqual(1, r6.Ignored.Count);
            AssertEqual("OPENCLAW_SHELL", r6.Ignored[0].Name);
        }

        private static void TestSessionIds()
        {
            Agent? ampFallback = Detector.FromEnv(Env(("AGENT", "amp"), ("AGENT_THREAD_ID", "T-fb"))).Detect();
            AssertEqual("T-fb", ampFallback!.SessionId);
            AssertEqual("amp:T-fb", ampFallback.ScopedSessionId);

            Agent? ampPrimary = Detector.FromEnv(Env(
                ("AMP_CURRENT_THREAD_ID", "T-pri"),
                ("AGENT_THREAD_ID", "T-fb"))).Detect();
            AssertEqual("T-pri", ampPrimary!.SessionId);
        }

        private static void TestFromLookupDelegate()
        {
            Detector d = Detector.FromEnv(name => name == "CODEX_CI" ? "1" : null);
            AssertEqual(AgentId.Codex, d.Detect()!.Id);
        }

        private static void TestNoFilesystem()
        {
            Detector d = Detector.FromEnv(Env())
                .WithFileExists(p => p == "/opt/.devin")
                .NoFilesystem();
            Assert(!d.IsAiAgent(), "NoFilesystem must disable file marker detection");
        }

        private static void TestScrubAndImpersonateEnv()
        {
            var env = Env(
                ("PATH", "/usr/bin"),
                ("HOME", "/home/user"),
                ("CLAUDECODE", "1"),
                ("CLAUDE_CODE_SESSION_ID", "s-1"),
                ("TRACEPARENT", "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"),
                ("PS1", "###PS1JSON###{}###PS1END###"),
                ("PAGER", "less"),
                ("AWS_EXECUTION_ENV", "AWS_Lambda_nodejs22.x"));

            Dictionary<string, string> scrubbed = AgentDetector.ScrubEnv(env);
            AssertEqual("/usr/bin", scrubbed["PATH"]);
            AssertEqual("/home/user", scrubbed["HOME"]);
            AssertEqual("less", scrubbed["PAGER"]);
            AssertEqual("AWS_Lambda_nodejs22.x", scrubbed["AWS_EXECUTION_ENV"]);
            Assert(!scrubbed.ContainsKey("CLAUDECODE"), "CLAUDECODE removed");
            Assert(!scrubbed.ContainsKey("CLAUDE_CODE_SESSION_ID"), "CLAUDE_CODE_SESSION_ID removed");
            Assert(!scrubbed.ContainsKey("TRACEPARENT"), "TRACEPARENT removed");
            Assert(!scrubbed.ContainsKey("PS1"), "Agent PS1 removed");
            Assert(!Detector.FromEnv(scrubbed).IsAiAgent(), "Scrubbed env must not detect");

            Dictionary<string, string> imp = AgentDetector.ImpersonateEnv(AgentId.Codex, env);
            AssertEqual("codex", imp["AI_AGENT"]);
            AssertEqual(AgentId.Codex, Detector.FromEnv(imp).Detect()!.Id);
        }

        private static void TestProcessStartInfoScrubAndImpersonate()
        {
            var psi = new ProcessStartInfo("echo") { UseShellExecute = false };
            psi.Environment["CLAUDECODE"] = "1";
            psi.Environment["PAGER"] = "head -n 10000 | cat";
            psi.Environment["MY_CUSTOM_VAR"] = "keep-me";

            ProcessStartInfo returned = AgentDetector.Scrub(psi);
            Assert(ReferenceEquals(psi, returned), "Scrub should return same ProcessStartInfo");
            Assert(!psi.Environment.ContainsKey("CLAUDECODE"), "CLAUDECODE removed from psi");
            Assert(!psi.Environment.ContainsKey("PAGER"), "Agent PAGER removed from psi");
            AssertEqual("keep-me", psi.Environment["MY_CUSTOM_VAR"]);

            AgentDetector.Impersonate(psi, AgentId.Cursor);
            AssertEqual("cursor", psi.Environment["AI_AGENT"]);
        }

        private static void TestDetectionEnvVars()
        {
            IReadOnlyList<string> vars = AgentDetector.DetectionEnvVars();
            Assert(vars.Count > 100, $"Expected > 100 detection env vars, got {vars.Count}");
            AssertEqual("AI_AGENT", vars[0]);
            AssertEqual("AGENT", vars[1]);
        }

        private static void TestSignalKindWireNames()
        {
            AssertEqual("generic", SignalKind.Generic.ToWireName());
            AssertEqual("refinement", SignalKind.Refinement.ToWireName());
            AssertEqual("tool_env", SignalKind.ToolEnv.ToWireName());
            AssertEqual("file", SignalKind.File.ToWireName());
            AssertEqual("generic_fallback", SignalKind.GenericFallback.ToWireName());
        }

        private static void TestUntrimmedValuePreservation()
        {
            // TrimmedExact preserves untrimmed value
            Agent? cursorCli = Detector.FromEnv(Env(("CURSOR_EXTENSION_HOST_ROLE", "  agent-exec \t"))).Detect();
            AssertEqual(AgentId.CursorCli, cursorCli!.Id);
            AssertEqual(new EnvVarSignal("CURSOR_EXTENSION_HOST_ROLE", "  agent-exec \t"), cursorCli.Signal);

            // Nonblank preserves untrimmed value (e.g. session ID)
            Agent? oc = Detector.FromEnv(Env(("OPENCODE", "1"), ("OPENCODE_SESSION_ID", "  sess-1  "))).Detect();
            AssertEqual("  sess-1  ", oc!.SessionId);
        }

        private static void TestAsciiCaseInsensitivity()
        {
            // Non-ASCII Turkish dotless i / dotted I should NOT fold to ASCII 'i'
            Assert(!AgentIds.TryParse("CL\u0130NE", out _), "Non-ASCII dotted I must not match ASCII 'i'");
            Assert(AgentIds.TryParse("CLINE", out AgentId id) && id == AgentId.Cline, "ASCII uppercase must match");
        }

        private static void TestProcessDetector()
        {
            // Smoke test that live Process() APIs run without throwing
            _ = AgentDetector.IsAiAgent();
            _ = AgentDetector.Detect();
            _ = AgentDetector.DetectAll();
            _ = AgentDetector.Explain();
            Dictionary<string, string> scrubbed = AgentDetector.ScrubEnv();
            Assert(!Detector.FromEnv(scrubbed).IsAiAgent(), "Scrubbed process env should not detect");
        }
    }
}
