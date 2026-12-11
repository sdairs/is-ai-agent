import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  ALL_AGENT_IDS,
  Agent,
  AgentId,
  Detector,
  agentAliases,
  agentIdFromGenericEnv,
  agentName,
  allAgentIds,
  detect,
  detectAll,
  detectionEnvVars,
  explain,
  hasSessionIdSupport,
  impersonateEnv,
  isAiAgent,
  isKnownAgentId,
  parseAgentId,
  scrubEnv,
} from "../dist/esm/index.js";

describe("AgentId metadata and parsing", () => {
  it("lists all known agent IDs without Unknown", () => {
    const ids = allAgentIds();
    assert.equal(ids.length, 79);
    assert.equal(ids, ALL_AGENT_IDS);
    assert.equal(ids.includes(AgentId.Unknown), false);
    for (const id of ids) {
      assert.equal(isKnownAgentId(id), true);
      assert.ok(agentName(id).length > 0);
      const aliases = agentAliases(id);
      assert.equal(aliases[0], id);
      assert.equal(parseAgentId(id), id);
      assert.equal(agentIdFromGenericEnv(id), id);
    }
    assert.equal(isKnownAgentId(AgentId.Unknown), false);
    assert.equal(agentName(AgentId.Unknown), "AI agent");
    assert.deepEqual(agentAliases(AgentId.Unknown), []);
    assert.equal(hasSessionIdSupport(AgentId.Unknown), false);
    assert.equal(hasSessionIdSupport(AgentId.ClaudeCode), true);
    assert.equal(hasSessionIdSupport(AgentId.Goose), true);
    assert.equal(hasSessionIdSupport(AgentId.GeminiCli), false);
  });

  it("parses slugs, aliases, and unknown safely without prototype pollution", () => {
    assert.equal(parseAgentId("  Claude-Code  "), AgentId.ClaudeCode);
    assert.equal(parseAgentId("claudecode"), AgentId.ClaudeCode);
    assert.equal(parseAgentId("UNKNOWN"), AgentId.Unknown);
    assert.equal(parseAgentId("claude-code@1.2.3"), null);
    assert.equal(parseAgentId("claude-code_2.1.0_cli"), null);
    assert.equal(parseAgentId("toString"), null);
    assert.equal(parseAgentId("constructor"), null);
    assert.equal(parseAgentId("__proto__"), null);
    assert.equal(parseAgentId("hasOwnProperty"), null);
  });

  it("classifies generic env values across all 3 stages", () => {
    assert.equal(agentIdFromGenericEnv("github_copilot_vscode_agent"), AgentId.GitHubCopilot);
    assert.equal(agentIdFromGenericEnv("github_copilot_vscode_agent@1.2.3"), AgentId.GitHubCopilot);
    assert.equal(agentIdFromGenericEnv("v0@1.2.3"), AgentId.V0);
    assert.equal(agentIdFromGenericEnv("claude-code_2-1-201_agent"), AgentId.ClaudeCode);
    assert.equal(agentIdFromGenericEnv("devin_3000-11-1_agent"), AgentId.Devin);
    assert.equal(agentIdFromGenericEnv("pi_worker_1"), null);
    assert.equal(agentIdFromGenericEnv("grok_build"), null);
    assert.equal(agentIdFromGenericEnv("unknown"), null);
  });
});

describe("Detector env sources and core detection", () => {
  it("supports plain objects, Maps, and lookup functions", () => {
    const fromRecord = Detector.fromEnv({ CLAUDECODE: "1" }).detect();
    const fromMap = Detector.fromEnv(new Map([["CLAUDECODE", "1"]])).detect();
    const fromFn = Detector.fromEnv((k) => (k === "CLAUDECODE" ? "1" : undefined)).detect();

    assert.ok(fromRecord instanceof Agent);
    assert.equal(fromRecord.id, AgentId.ClaudeCode);
    assert.equal(fromMap?.id, AgentId.ClaudeCode);
    assert.equal(fromFn?.id, AgentId.ClaudeCode);
    assert.equal(fromRecord.is(AgentId.ClaudeCode), true);
    assert.equal(fromRecord.is(AgentId.Codex), false);
    assert.equal(fromRecord.isKnown(), true);
  });

  it("serializes Agent cleanly with JSON.stringify", () => {
    const agent = Detector.fromEnv({
      CLAUDECODE: "1",
      CLAUDE_CODE_SESSION_ID: "sess-42",
      TRACEPARENT: "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
    }).detect();
    assert.ok(agent !== null);
    const parsed = JSON.parse(JSON.stringify(agent));
    assert.deepEqual(parsed, {
      id: "claude-code",
      name: "Claude Code",
      signal: { type: "env", name: "CLAUDECODE", value: "1" },
      sessionId: "sess-42",
      traceparent: "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
    });
    assert.equal(agent.scopedSessionId(), "claude-code:sess-42");
    assert.equal(agent.traceId(), "0af7651916cd43dd8448eb211c80319c");
    assert.equal(agent.parentId(), "b7ad6b7169203331");
    assert.equal(agent.traceSampled(), true);
  });

  it("validates W3C traceparent strictly including future versions", () => {
    const unsampled = Detector.fromEnv({
      CLAUDECODE: "1",
      TRACEPARENT: "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00",
    }).detect();
    assert.equal(unsampled?.traceSampled(), false);

    const future = Detector.fromEnv({
      CLAUDECODE: "1",
      TRACEPARENT: "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra",
    }).detect();
    assert.equal(future?.traceId(), "0af7651916cd43dd8448eb211c80319c");
    assert.equal(future?.parentId(), "b7ad6b7169203331");
    assert.equal(future?.traceSampled(), true);

    const blank = Detector.fromEnv({
      CLAUDECODE: "1",
      TRACEPARENT: "   \t ",
    }).detect();
    assert.equal(blank?.traceparent, null);

    for (const bad of [
      "garbage",
      "00-tooshort-b7ad6b7169203331-01",
      "00-00000000000000000000000000000000-b7ad6b7169203331-01",
      "00-0AF7651916CD43DD8448EB211C80319C-b7ad6b7169203331-01",
      "ff-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
      "00-0af7651916cd43dd8448eb211c80319c-0000000000000000-01",
      "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra",
    ]) {
      const a = Detector.fromEnv({ CLAUDECODE: "1", TRACEPARENT: bad }).detect();
      assert.equal(a?.traceparent, bad);
      assert.equal(a?.traceId(), null);
      assert.equal(a?.parentId(), null);
      assert.equal(a?.traceSampled(), null);
    }
  });

  it("handles Cowork refinement, deduplication, and non-hijacking", () => {
    const report = Detector.fromEnv({
      AI_AGENT: "claude-code_2-1-201_agent",
      CLAUDECODE: "1",
      CLAUDE_CODE_SESSION_ID: "s-1",
      CLAUDE_CODE_IS_COWORK: "1",
    }).explain();
    assert.equal(report.primary?.id, AgentId.Cowork);
    assert.equal(report.matches.length, 1);
    assert.equal(report.primary?.sessionId, "s-1");
    assert.ok(report.signals.some((s) => s.kind === "refinement" && s.agent === AgentId.Cowork));

    const amp = Detector.fromEnv({
      AMP_CURRENT_THREAD_ID: "t-1",
      CLAUDECODE: "1",
      CLAUDE_CODE_IS_COWORK: "1",
    }).detect();
    assert.equal(amp?.id, AgentId.Amp);
  });

  it("preserves untrimmed values for nonblank and trimmed_exact predicates", () => {
    const cursorCli = Detector.fromEnv({
      CURSOR_EXTENSION_HOST_ROLE: "  agent-exec  ",
    }).detect();
    assert.equal(cursorCli?.id, AgentId.CursorCli);
    assert.deepEqual(cursorCli?.signal, {
      type: "env",
      name: "CURSOR_EXTENSION_HOST_ROLE",
      value: "  agent-exec  ",
    });

    const grok = Detector.fromEnv({
      GROK_SESSION_ID: "  sess-9  ",
    }).detect();
    assert.equal(grok?.id, AgentId.GrokBuild);
    assert.deepEqual(grok?.signal, {
      type: "env",
      name: "GROK_SESSION_ID",
      value: "  sess-9  ",
    });
    assert.equal(grok?.sessionId, "  sess-9  ");
  });

  it("supports filesystem checks via withFileExists and disables via noFilesystem", () => {
    const d1 = Detector.fromEnv({}).withFileExists((p) => p === "/opt/.devin");
    assert.equal(d1.isAiAgent(), true);
    assert.equal(d1.detect()?.id, AgentId.Devin);
    assert.deepEqual(d1.detect()?.signal, { type: "file", path: "/opt/.devin" });

    const d2 = d1.noFilesystem();
    assert.equal(d2.isAiAgent(), false);
    assert.equal(d2.detect(), null);
  });

  it("handles dual fallbacks, blank/falsy generic values, and near-misses", () => {
    const dual = Detector.fromEnv({
      AI_AGENT: "custom-agent",
      AGENT: "1",
    }).explain();
    assert.equal(dual.primary?.id, AgentId.Unknown);
    assert.deepEqual(dual.primary?.signal, {
      type: "env",
      name: "AI_AGENT",
      value: "custom-agent",
    });
    assert.equal(dual.matches.length, 1);
    assert.equal(dual.signals.length, 2);

    const nearMiss = Detector.fromEnv({
      AGENT: "false",
      CURSOR_TRACE_ID: "trace-1",
      OPENCLAW_SHELL: "interactive",
    }).explain();
    assert.equal(nearMiss.primary, null);
    assert.equal(nearMiss.ignored.length, 3);
  });
});

describe("scrubEnv, impersonateEnv, and process helpers", () => {
  it("scrubs agent vars, preserves ambient vars, and strips undefined values", () => {
    const scrubbed = scrubEnv({
      PATH: "/usr/bin",
      HOME: "/home/dev",
      CLAUDECODE: "1",
      CLAUDE_CODE_SESSION_ID: "s-1",
      TRACEPARENT: "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
      PS1: "###PS1JSON###{}",
      PAGER: "less",
      UNDEF_KEY: undefined,
    });
    assert.deepEqual(scrubbed, {
      PATH: "/usr/bin",
      HOME: "/home/dev",
      PAGER: "less",
    });
    assert.equal(Detector.fromEnv(scrubbed).isAiAgent(), false);
  });

  it("impersonates an agent cleanly", () => {
    const env = impersonateEnv(AgentId.Codex, {
      PATH: "/usr/bin",
      CLAUDECODE: "1",
      AGENT: "goose",
    });
    assert.deepEqual(env, {
      PATH: "/usr/bin",
      AI_AGENT: "codex",
    });
    assert.equal(Detector.fromEnv(env).detect()?.id, AgentId.Codex);
  });

  it("exposes detectionEnvVars() as a defensive copy", () => {
    const vars = detectionEnvVars();
    assert.ok(vars.includes("AI_AGENT"));
    assert.ok(vars.includes("CLAUDECODE"));
    assert.ok(vars.includes("TRACEPARENT"));
    assert.notEqual(vars, detectionEnvVars());
  });

  it("runs top-level process helpers without throwing", () => {
    assert.equal(typeof isAiAgent(), "boolean");
    const detected = detect();
    assert.ok(detected === null || detected instanceof Agent);
    assert.ok(Array.isArray(detectAll()));
    const report = explain();
    assert.ok(Array.isArray(report.matches));
    assert.ok(typeof scrubEnv() === "object");
  });
});
