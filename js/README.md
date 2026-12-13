# `@sdairs/is-ai-agent`

Detect whether a CLI or script is being invoked by an AI coding agent, and identify which one.

- **Zero runtime dependencies**
- **Dual ESM + CommonJS** with full TypeScript declarations
- **Runtime portable** — works in Node 18+, Bun, Deno, and Edge/browser runtimes (via `Detector.fromEnv(...)`)
- **Identical detection semantics** across the 7-language `is-ai-agent` monorepo

## Installation

```bash
npm install @sdairs/is-ai-agent
```

## Quick Start

```ts
import {
  AgentId,
  Detector,
  detect,
  detectAll,
  explain,
  impersonateEnv,
  isAiAgent,
  scrubEnv,
} from "@sdairs/is-ai-agent";

if (isAiAgent()) {
  // Emit machine-friendly output
}

const agent = detect();
if (agent) {
  console.log(`Running under ${agent.name} (${agent.id})`);
  if (agent.sessionId) {
    console.log(`Session: ${agent.scopedSessionId()}`);
  }
  if (agent.traceId()) {
    console.log(`Trace: ${agent.traceId()} (sampled=${agent.traceSampled()})`);
  }
}
```

### CommonJS

```js
const { isAiAgent, detect, AgentId } = require("@sdairs/is-ai-agent");
```

### Custom Environments & Diagnostics

```ts
import { AgentId, Detector, impersonateEnv, scrubEnv } from "@sdairs/is-ai-agent";

// Pure env-map detection (no filesystem access — safe in browsers & Edge runtimes)
const detector = Detector.fromEnv({
  CLAUDECODE: "1",
  CLAUDE_CODE_SESSION_ID: "sess-123",
});

const agent = detector.detect();
// agent.id === AgentId.ClaudeCode
// agent.is(AgentId.ClaudeCode) === true
// agent.scopedSessionId() === "claude-code:sess-123"

// Full diagnostic report (primary, all matches, signals, ignored near-misses)
const report = detector.explain();

// Scrub agent markers before spawning a child process in integration tests
const cleanEnv = scrubEnv();

// Simulate a specific agent in a clean child environment
const simulatedEnv = impersonateEnv(AgentId.Codex, cleanEnv);
```

## API Overview

- **Top-level functions**: `isAiAgent()`, `detect()`, `detectAll()`, `explain()`, `detectionEnvVars()`, `scrubEnv(env?)`, `impersonateEnv(id, env?)`
- **`Detector`**: `Detector.process()`, `Detector.fromEnv(env)`, `.noFilesystem()`, `.withFileExists(fn)`, `.isAiAgent()`, `.detect()`, `.detectAll()`, `.explain()`
- **`Agent`**: properties `id`, `name`, `signal`, `sessionId`, `traceparent`; methods `isKnown()`, `is(id)`, `scopedSessionId()`, `traceId()`, `parentId()`, `traceSampled()`
- **`AgentId` helpers**: `AgentId`, `ALL_AGENT_IDS`, `allAgentIds()`, `agentName(id)`, `agentAliases(id)`, `isKnownAgentId(id)`, `hasSessionIdSupport(id)`, `parseAgentId(value)`, `agentIdFromGenericEnv(value)`

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
