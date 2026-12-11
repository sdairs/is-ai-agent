package io.github.sdairs.isaiagent;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

/**
 * Zero-dependency POJO test suite runnable both via Maven Surefire ({@code mvn test})
 * and directly via {@code javac} + {@code java}.
 */
public final class IsAiAgentTest {

    public void testAllKnownAgentsCountAndOrder() {
        List<AgentId> all = AgentId.all();
        assertEquals(79, all.size(), "expected 79 known agents");
        assertEquals(AgentId.CLAUDE_CODE, all.get(0), "first agent should be CLAUDE_CODE");
        assertFalse(all.contains(AgentId.UNKNOWN), "all() must exclude UNKNOWN");
        assertFalse(AgentId.UNKNOWN.isKnown(), "UNKNOWN.isKnown() must be false");
        assertTrue(AgentId.UNKNOWN.aliases().isEmpty(), "UNKNOWN.aliases() must be empty");
        for (AgentId id : all) {
            assertTrue(id.isKnown(), id + " must be known");
            assertFalse(id.aliases().isEmpty(), id + " must include its canonical slug in aliases()");
            assertEquals(id.slug(), id.aliases().get(0), id + " first alias must be slug");
            assertEquals(id, AgentId.parse(id.slug()), "slug must round-trip via parse()");
            assertEquals(
                    Optional.of(id),
                    AgentId.fromGenericEnv(id.slug()),
                    "slug must round-trip via fromGenericEnv()");
        }
    }

    public void testParseAndTryParse() {
        assertEquals(AgentId.CLAUDE_CODE, AgentId.parse("claude-code"), "exact slug");
        assertEquals(AgentId.CLAUDE_CODE, AgentId.parse("  Claude  "), "trimmed mixed-case alias");
        assertEquals(AgentId.GITHUB_COPILOT, AgentId.parse("github_copilot_vscode_agent"), "alias");
        assertEquals(AgentId.UNKNOWN, AgentId.parse(" UNKNOWN "), "unknown parses to UNKNOWN");

        assertEquals(Optional.empty(), AgentId.tryParse(null), "null returns empty");
        assertEquals(Optional.empty(), AgentId.tryParse("   "), "blank returns empty");
        assertEquals(Optional.empty(), AgentId.tryParse("not-an-agent"), "unrecognized returns empty");
        assertEquals(
                Optional.empty(),
                AgentId.tryParse("claude-code@1.0.0"),
                "parse does not strip @version");

        boolean threw = false;
        try {
            AgentId.parse("definitely-not-an-agent");
        } catch (IllegalArgumentException ex) {
            threw = true;
            assertTrue(
                    ex.getMessage().contains("definitely-not-an-agent"),
                    "exception message includes input");
        }
        assertTrue(threw, "parse() must throw IllegalArgumentException on unknown input");
    }

    public void testFromGenericEnvThreeStageClassification() {
        assertEquals(Optional.of(AgentId.GITHUB_COPILOT), AgentId.fromGenericEnv("github_copilot_vscode_agent"), "stage 1 whole");
        assertEquals(Optional.of(AgentId.GOOSE), AgentId.fromGenericEnv("goose@1.2.3"), "stage 2 @version");
        assertEquals(Optional.of(AgentId.GITHUB_COPILOT), AgentId.fromGenericEnv("github_copilot_vscode_agent@2.0"), "stage 2 whole + @version");
        assertEquals(Optional.of(AgentId.CLAUDE_CODE), AgentId.fromGenericEnv("claude-code_2.1.0_cli"), "stage 3 _<digit>");
        assertEquals(Optional.of(AgentId.DEVIN), AgentId.fromGenericEnv("devin_3000-11-1_agent"), "stage 3 _<digit> hyphenated");
        assertEquals(Optional.empty(), AgentId.fromGenericEnv("pi_worker_1"), "non-digit after _ not stripped");
        assertEquals(Optional.empty(), AgentId.fromGenericEnv("grok_build"), "non-digit after _ not stripped");
        assertEquals(Optional.empty(), AgentId.fromGenericEnv("1"), "truthy bare value is not known");
        assertEquals(Optional.empty(), AgentId.fromGenericEnv(null), "null returns empty");
    }

    public void testStripNotTrimControlCharacters() {
        // String.trim() erroneously strips '\u0001', while String.strip() preserves it (matching Rust str::trim()).
        assertEquals(
                Optional.empty(),
                AgentId.tryParse("\u0001claude\u0001"),
                "control chars must not be stripped");
        Detector d = Detector.fromEnv(Map.of("AGENT", "\u0001false\u0001"));
        DetectionReport report = d.explain();
        assertEquals(1, report.ignored().size(), "unrecognized legacy AGENT");
        assertEquals(
                "unrecognized legacy AGENT value",
                report.ignored().get(0).reason(),
                "control-char-wrapped false is not falsy");
    }

    public void testDetectorGenericAndPrecedence() {
        Detector empty = Detector.fromEnv(Map.of());
        assertFalse(empty.isAiAgent(), "empty env is not an AI agent");
        assertEquals(Optional.empty(), empty.detect(), "empty env detects nothing");
        assertTrue(empty.detectAll().isEmpty(), "empty detectAll");

        // Known generic overrides tool env; Cowork refinement still applies to Claude Code.
        Detector cowork =
                Detector.fromEnv(
                        Map.of(
                                "AI_AGENT", "claude-code_2-1-201_agent",
                                "CLAUDECODE", "1",
                                "CLAUDE_CODE_SESSION_ID", "sess-42",
                                "CLAUDE_CODE_IS_COWORK", "1"));
        assertTrue(cowork.isAiAgent(), "cowork detected");
        Agent agent = cowork.detect().orElseThrow();
        assertEquals(AgentId.COWORK, agent.id(), "refined to COWORK");
        assertEquals("Claude Cowork", agent.name(), "display name");
        assertTrue(agent.isKnown(), "isKnown");
        assertTrue(agent.is(AgentId.COWORK), "is(COWORK)");
        assertEquals(Optional.of("sess-42"), agent.sessionId(), "session id preserved after refinement");
        assertEquals(Optional.of("cowork:sess-42"), agent.scopedSessionId(), "scoped session id");
        assertEquals(
                "env AI_AGENT=claude-code_2-1-201_agent",
                agent.signal().describe(),
                "signal describe()");

        // Cowork refinement does not hijack other agents (e.g. Amp).
        Detector amp =
                Detector.fromEnv(
                        Map.of(
                                "AMP_CURRENT_THREAD_ID", "t-1",
                                "CLAUDECODE", "1",
                                "CLAUDE_CODE_IS_COWORK", "1"));
        assertEquals(AgentId.AMP, amp.detect().orElseThrow().id(), "Amp outranks ClaudeCode");
        assertEquals(2, amp.detectAll().size(), "Amp and Cowork both detected in detectAll");
        assertEquals(AgentId.COWORK, amp.detectAll().get(1).id(), "secondary is Cowork");
    }

    public void testFilesystemSignalsAndNoFilesystem() {
        Detector withDevin = Detector.fromEnv(Map.of()).withFileExists(p -> p.equals("/opt/.devin"));
        assertTrue(withDevin.isAiAgent(), "devin file detected");
        Agent agent = withDevin.detect().orElseThrow();
        assertEquals(AgentId.DEVIN, agent.id(), "DEVIN");
        assertEquals(new Signal.File("/opt/.devin"), agent.signal(), "file signal");
        assertEquals("file /opt/.devin", agent.signal().describe(), "file signal describe()");

        Detector disabled = withDevin.noFilesystem();
        assertFalse(disabled.isAiAgent(), "noFilesystem disables file checks");
        assertEquals(Optional.empty(), disabled.detect(), "noFilesystem detects nothing");
    }

    public void testTraceparentParsingAndValidation() {
        String validSampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01";
        Agent a1 =
                Detector.fromEnv(Map.of("CLAUDECODE", "1", "TRACEPARENT", validSampled))
                        .detect()
                        .orElseThrow();
        assertEquals(Optional.of(validSampled), a1.traceparent(), "raw traceparent");
        assertEquals(Optional.of("0af7651916cd43dd8448eb211c80319c"), a1.traceId(), "traceId");
        assertEquals(Optional.of("b7ad6b7169203331"), a1.parentId(), "parentId");
        assertEquals(Optional.of(Boolean.TRUE), a1.traceSampled(), "sampled=true");

        String validUnsampledFuture =
                "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00-future";
        Agent a2 =
                Detector.fromEnv(Map.of("CLAUDECODE", "1", "TRACEPARENT", validUnsampledFuture))
                        .detect()
                        .orElseThrow();
        assertEquals(Optional.of(Boolean.FALSE), a2.traceSampled(), "future version sampled=false");

        String[] badValues = {
            "garbage",
            "00-tooshort-b7ad6b7169203331-01",
            "00-00000000000000000000000000000000-b7ad6b7169203331-01",
            "00-0AF7651916CD43DD8448EB211C80319C-b7ad6b7169203331-01",
            "ff-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            "00-0af7651916cd43dd8448eb211c80319c-0000000000000000-01",
            "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra",
            "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-",
        };
        for (String bad : badValues) {
            Agent a =
                    Detector.fromEnv(Map.of("CLAUDECODE", "1", "TRACEPARENT", bad))
                            .detect()
                            .orElseThrow();
            assertEquals(Optional.of(bad), a.traceparent(), "raw malformed traceparent preserved");
            assertEquals(Optional.empty(), a.traceId(), "malformed traceId rejected: " + bad);
            assertEquals(Optional.empty(), a.parentId(), "malformed parentId rejected: " + bad);
            assertEquals(Optional.empty(), a.traceSampled(), "malformed sampled rejected: " + bad);
        }
    }

    public void testScrubEnvAndImpersonateEnv() {
        Map<String, String> env = new HashMap<>();
        env.put("PATH", "/usr/bin");
        env.put("HOME", "/home/alice");
        env.put("CLAUDECODE", "1");
        env.put("CLAUDE_CODE_SESSION_ID", "s-1");
        env.put("TRACEPARENT", "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01");
        env.put("PAGER", "head -n 10000 | cat");
        env.put("AWS_EXECUTION_ENV", "AWS_Lambda_nodejs22.x");

        Map<String, String> scrubbed = IsAiAgent.scrubEnv(env);
        assertEquals("/usr/bin", scrubbed.get("PATH"), "PATH preserved");
        assertEquals("/home/alice", scrubbed.get("HOME"), "HOME preserved");
        assertEquals("AWS_Lambda_nodejs22.x", scrubbed.get("AWS_EXECUTION_ENV"), "non-agent AWS_EXECUTION_ENV preserved");
        assertFalse(scrubbed.containsKey("CLAUDECODE"), "CLAUDECODE removed");
        assertFalse(scrubbed.containsKey("CLAUDE_CODE_SESSION_ID"), "session var removed");
        assertFalse(scrubbed.containsKey("TRACEPARENT"), "TRACEPARENT removed");
        assertFalse(scrubbed.containsKey("PAGER"), "agent PAGER removed");
        assertFalse(Detector.fromEnv(scrubbed).isAiAgent(), "scrubbed env detects no agent");

        Map<String, String> impersonated = IsAiAgent.impersonateEnv(env, AgentId.CODEX);
        assertEquals("codex", impersonated.get("AI_AGENT"), "AI_AGENT set to codex");
        assertEquals(AgentId.CODEX, Detector.fromEnv(impersonated).detect().orElseThrow().id(), "impersonated detects CODEX");
    }

    public void testProcessBuilderScrubAndImpersonate() {
        ProcessBuilder pb = new ProcessBuilder("true");
        pb.environment().put("MY_APP_VAR", "keep-me");
        pb.environment().put("CLAUDECODE", "1");
        pb.environment().put("AGENT", "goose");
        pb.environment().put("OR_APP_NAME", "Aider");
        pb.environment().put("PAGER", "less -R");

        ProcessBuilder returned = IsAiAgent.scrub(pb);
        assertTrue(returned == pb, "scrub returns same ProcessBuilder for chaining");
        assertEquals("keep-me", pb.environment().get("MY_APP_VAR"), "custom var preserved");
        assertEquals("less -R", pb.environment().get("PAGER"), "normal PAGER preserved");
        assertFalse(pb.environment().containsKey("CLAUDECODE"), "CLAUDECODE removed");
        assertFalse(pb.environment().containsKey("AGENT"), "AGENT removed");
        assertFalse(pb.environment().containsKey("OR_APP_NAME"), "agent OR_APP_NAME removed");
        assertFalse(Detector.fromEnv(pb.environment()).isAiAgent(), "scrubbed pb env has no agent");

        ProcessBuilder imp = IsAiAgent.impersonate(pb, AgentId.GOOSE);
        assertTrue(imp == pb, "impersonate returns same ProcessBuilder");
        assertEquals("goose", pb.environment().get("AI_AGENT"), "AI_AGENT set to goose");
        assertEquals(
                AgentId.GOOSE,
                Detector.fromEnv(pb.environment()).detect().orElseThrow().id(),
                "impersonated pb detects GOOSE");
    }

    public void testDetectionEnvVarsUnmodifiable() {
        List<String> vars = IsAiAgent.detectionEnvVars();
        assertTrue(vars.contains("AI_AGENT"), "contains AI_AGENT");
        assertTrue(vars.contains("AGENT"), "contains AGENT");
        assertTrue(vars.contains("TRACEPARENT"), "contains TRACEPARENT");
        assertTrue(vars.contains("CLAUDECODE"), "contains CLAUDECODE");
        boolean threw = false;
        try {
            vars.add("MUTATE");
        } catch (UnsupportedOperationException ex) {
            threw = true;
        }
        assertTrue(threw, "detectionEnvVars() must be unmodifiable");
    }

    public static void main(String[] args) throws Throwable {
        IsAiAgentTest suite = new IsAiAgentTest();
        Method[] methods = IsAiAgentTest.class.getDeclaredMethods();
        Arrays.sort(methods, Comparator.comparing(Method::getName));
        int passed = 0;
        for (Method m : methods) {
            if (m.getName().startsWith("test") && m.getParameterCount() == 0) {
                try {
                    m.invoke(suite);
                    passed++;
                } catch (InvocationTargetException e) {
                    throw e.getCause();
                }
            }
        }
        System.out.println("IsAiAgentTest: " + passed + " tests passed.");
    }

    private static void assertTrue(boolean cond, String msg) {
        if (!cond) {
            throw new AssertionError("Expected true: " + msg);
        }
    }

    private static void assertFalse(boolean cond, String msg) {
        if (cond) {
            throw new AssertionError("Expected false: " + msg);
        }
    }

    private static void assertEquals(Object expected, Object actual, String msg) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(msg + " — expected: <" + expected + ">, actual: <" + actual + ">");
        }
    }
}
