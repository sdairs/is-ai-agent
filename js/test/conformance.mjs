#!/usr/bin/env node
/**
 * Zero-dependency JS conformance driver for `spec/conformance.json`.
 *
 * Protocol:
 *   stdin:  {"list_agents": true, "cases": [...]}
 *   stdout: {"agents": [...], "results": [...]}
 */

import {
  Detector,
  agentAliases,
  agentIdFromGenericEnv,
  agentName,
  allAgentIds,
  hasSessionIdSupport,
  impersonateEnv,
  parseAgentId,
  scrubEnv,
} from "../dist/esm/index.js";

function signalToJson(signal) {
  if (signal.type === "env") {
    return { type: "env", name: signal.name, value: signal.value };
  }
  return { type: "file", path: signal.path };
}

function agentToJson(agent) {
  if (agent === null) {
    return null;
  }
  return {
    id: agent.id,
    name: agent.name,
    is_known: agent.isKnown(),
    signal: signalToJson(agent.signal),
    session_id: agent.sessionId,
    scoped_session_id: agent.scopedSessionId(),
    traceparent: agent.traceparent,
    trace_id: agent.traceId(),
    parent_id: agent.parentId(),
    trace_sampled: agent.traceSampled(),
  };
}

function reportToJson(report) {
  return {
    primary: agentToJson(report.primary),
    matches: report.matches.map(agentToJson),
    signals: report.signals.map((sig) => ({
      agent: sig.agent,
      kind: sig.kind,
      signal: signalToJson(sig.signal),
    })),
    ignored: report.ignored.map((ig) => ({
      name: ig.name,
      value: ig.value,
      reason: ig.reason,
    })),
  };
}

function sortedObject(obj) {
  const out = {};
  for (const key of Object.keys(obj).sort()) {
    out[key] = obj[key];
  }
  return out;
}

function runCase(c) {
  switch (c.kind) {
    case "explain": {
      const files = new Set(Array.isArray(c.files) ? c.files : []);
      const detector = Detector.fromEnv(c.env).withFileExists((p) => files.has(p));
      const report = detector.explain();
      return {
        id: c.id,
        is_ai_agent: detector.isAiAgent(),
        detect: agentToJson(detector.detect()),
        detect_all: detector.detectAll().map(agentToJson),
        explain: reportToJson(report),
      };
    }
    case "parse_agent_id": {
      const parsed = parseAgentId(c.input);
      return {
        id: c.id,
        ok: parsed !== null,
        agent_id: parsed,
      };
    }
    case "from_generic_env": {
      return {
        id: c.id,
        agent_id: agentIdFromGenericEnv(c.input),
      };
    }
    case "scrub_env": {
      let out;
      if (typeof c.impersonate === "string") {
        const target = parseAgentId(c.impersonate);
        if (target === null) {
          throw new Error(`invalid impersonate slug: ${c.impersonate}`);
        }
        out = impersonateEnv(target, c.env);
      } else {
        out = scrubEnv(c.env);
      }
      return {
        id: c.id,
        env: sortedObject(out),
      };
    }
    default:
      throw new Error(`unknown conformance case kind: ${c.kind}`);
  }
}

async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

const rawInput = await readStdin();
const request = JSON.parse(rawInput);

const agents = request.list_agents
  ? allAgentIds().map((id) => ({
      id,
      name: agentName(id),
      aliases: [...agentAliases(id)],
      has_session_id: hasSessionIdSupport(id),
    }))
  : [];

const cases = Array.isArray(request.cases) ? request.cases : [];
const results = cases.map(runCase);

process.stdout.write(`${JSON.stringify({ agents, results })}\n`);
