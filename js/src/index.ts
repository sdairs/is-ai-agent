import {
  AGENT_META,
  ALIAS_TO_AGENT_ID,
  ALL_AGENT_IDS,
  AgentId,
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
  type EnvPredicate,
  type KnownAgentId,
} from "./generated.js";

export { ALL_AGENT_IDS, AgentId, type KnownAgentId };

declare const require: ((id: string) => unknown) | undefined;

/** The environment variable or filesystem marker that triggered detection. */
export type Signal =
  | { readonly type: "env"; readonly name: string; readonly value: string }
  | { readonly type: "file"; readonly path: string };

/** Classification of how a signal contributed to a `DetectionReport`. */
export type SignalKind =
  | "generic"
  | "refinement"
  | "tool_env"
  | "file"
  | "generic_fallback";

/** A single matching signal captured during `explain()`. */
export interface MatchedSignal {
  readonly agent: AgentId;
  readonly signal: Signal;
  readonly kind: SignalKind;
}

/** A notable environment variable that was inspected and intentionally ignored. */
export interface IgnoredSignal {
  readonly name: string;
  readonly value: string;
  readonly reason: string;
}

/** Full diagnostic output from `explain()`. */
export interface DetectionReport {
  readonly primary: Agent | null;
  readonly matches: readonly Agent[];
  readonly signals: readonly MatchedSignal[];
  readonly ignored: readonly IgnoredSignal[];
}

/** Source of environment variables for `Detector.fromEnv(...)`. */
export type EnvSource =
  | Readonly<Record<string, string | undefined>>
  | ReadonlyMap<string, string | undefined>
  | ((name: string) => string | undefined);

type EnvLookup = (name: string) => string | undefined;
type FileExistsFn = (path: string) => boolean;

const SHARED_AMBIENT_VAR_SET: ReadonlySet<string> = new Set(SHARED_AMBIENT_VARS);
const FALSY_VALUE_SET: ReadonlySet<string> = new Set(FALSY_VALUES);
const TRUTHY_VALUE_SET: ReadonlySet<string> = new Set(TRUTHY_VALUES);
const HAS_OWN = Object.prototype.hasOwnProperty;

/** A detected AI coding agent and the primary signal that revealed it. */
export class Agent {
  /** Canonical identifier for the detected agent. */
  readonly id: AgentId;
  /** Human-readable display name (e.g. `"Claude Code"`). */
  readonly name: string;
  /** The primary environment variable or filesystem signal that triggered detection. */
  readonly signal: Signal;
  /** Opaque correlation ID for the detected harness, or `null` when unavailable. */
  readonly sessionId: string | null;
  /** Raw W3C Trace Context `TRACEPARENT` value from the environment, or `null`. */
  readonly traceparent: string | null;

  constructor(fields: {
    readonly id: AgentId;
    readonly name: string;
    readonly signal: Signal;
    readonly sessionId: string | null;
    readonly traceparent: string | null;
  }) {
    this.id = fields.id;
    this.name = fields.name;
    this.signal = fields.signal;
    this.sessionId = fields.sessionId;
    this.traceparent = fields.traceparent;
  }

  /** Returns `true` if this agent has a specific known identity (not `AgentId.Unknown`). */
  isKnown(): boolean {
    return isKnownAgentId(this.id);
  }

  /** Returns `true` if this agent's `id` matches the provided `AgentId`. */
  is(id: AgentId): boolean {
    return this.id === id;
  }

  /**
   * Returns the session ID namespaced with the canonical agent slug
   * (`"<slug>:<sessionId>"`), or `null` when `sessionId` is `null`.
   */
  scopedSessionId(): string | null {
    return this.sessionId !== null ? `${this.id}:${this.sessionId}` : null;
  }

  /**
   * Returns the 32-hex-digit W3C Trace Context `trace-id` extracted from
   * `traceparent`, or `null` when absent or malformed.
   */
  traceId(): string | null {
    if (this.traceparent === null) {
      return null;
    }
    return parseTraceparent(this.traceparent)?.traceId ?? null;
  }

  /**
   * Returns the 16-hex-digit W3C Trace Context `parent-id` extracted from
   * `traceparent`, or `null` when absent or malformed.
   */
  parentId(): string | null {
    if (this.traceparent === null) {
      return null;
    }
    return parseTraceparent(this.traceparent)?.parentId ?? null;
  }

  /**
   * Returns whether the W3C Trace Context `sampled` flag (bit 0 of `trace-flags`)
   * is set in `traceparent`, or `null` when absent or malformed.
   */
  traceSampled(): boolean | null {
    if (this.traceparent === null) {
      return null;
    }
    const parsed = parseTraceparent(this.traceparent);
    return parsed !== null ? (parsed.flags & 0x01) !== 0 : null;
  }
}

interface ParsedTraceParent {
  readonly traceId: string;
  readonly parentId: string;
  readonly flags: number;
}

function isLowerHex(value: string, expectedLen: number): boolean {
  if (value.length !== expectedLen) {
    return false;
  }
  for (let i = 0; i < value.length; i++) {
    const code = value.charCodeAt(i);
    const isDigit = code >= 48 && code <= 57; // '0'..'9'
    const isHexLower = code >= 97 && code <= 102; // 'a'..'f'
    if (!isDigit && !isHexLower) {
      return false;
    }
  }
  return true;
}

function hasNonZeroChar(value: string): boolean {
  for (let i = 0; i < value.length; i++) {
    if (value.charCodeAt(i) !== 48) {
      return true;
    }
  }
  return false;
}

function parseTraceparent(raw: string): ParsedTraceParent | null {
  const parts = raw.split("-");
  if (parts.length < 4) {
    return null;
  }
  const version = parts[0];
  const traceId = parts[1];
  const parentId = parts[2];
  const flagsStr = parts[3];
  if (
    version === undefined ||
    traceId === undefined ||
    parentId === undefined ||
    flagsStr === undefined
  ) {
    return null;
  }
  if (version === "00" && parts.length > 4) {
    return null;
  }
  const valid =
    isLowerHex(version, 2) &&
    version !== "ff" &&
    isLowerHex(traceId, 32) &&
    hasNonZeroChar(traceId) &&
    isLowerHex(parentId, 16) &&
    hasNonZeroChar(parentId) &&
    isLowerHex(flagsStr, 2);
  if (!valid) {
    return null;
  }
  const flags = Number.parseInt(flagsStr, 16);
  return { traceId, parentId, flags };
}

function toAsciiLowerCase(value: string): string {
  if (!/[A-Z]/.test(value)) {
    return value;
  }
  return value.replace(/[A-Z]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) + 32));
}

function nonempty(value: string | undefined): string | null {
  return value !== undefined && value.length > 0 ? value : null;
}

function nonblank(value: string | undefined): string | null {
  return value !== undefined && value.trim().length > 0 ? value : null;
}

function isFalsy(value: string): boolean {
  return FALSY_VALUE_SET.has(toAsciiLowerCase(value.trim()));
}

function isTruthy(value: string): boolean {
  return TRUTHY_VALUE_SET.has(toAsciiLowerCase(value.trim()));
}

function genericValue(value: string | undefined): string | null {
  const nb = nonblank(value);
  return nb !== null && !isFalsy(nb) ? nb : null;
}

function classifyAgentValue(value: string): AgentId {
  const key = toAsciiLowerCase(value.trim());
  if (HAS_OWN.call(ALIAS_TO_AGENT_ID, key)) {
    const found = ALIAS_TO_AGENT_ID[key];
    if (found !== undefined) {
      return found;
    }
  }
  return AgentId.Unknown;
}

/**
 * Classifies a generic `AI_AGENT`/`AGENT` value in three stages:
 * 1. Whole trimmed value (e.g. `github_copilot_vscode_agent`).
 * 2. Prefix before `@` (e.g. `v0@1.2.3`).
 * 3. Prefix before `_<digit>...` (e.g. `claude-code_2.1.0_cli`).
 */
function classifyGenericValue(value: string): AgentId {
  const trimmed = value.trim();
  const whole = classifyAgentValue(trimmed);
  if (isKnownAgentId(whole)) {
    return whole;
  }

  let base = trimmed;
  const atIndex = trimmed.indexOf("@");
  if (atIndex !== -1) {
    const head = trimmed.slice(0, atIndex);
    const byAt = classifyAgentValue(head);
    if (isKnownAgentId(byAt)) {
      return byAt;
    }
    base = head;
  }

  const underscoreIndex = base.indexOf("_");
  if (underscoreIndex !== -1 && underscoreIndex + 1 < base.length) {
    const nextCode = base.charCodeAt(underscoreIndex + 1);
    if (nextCode >= 48 && nextCode <= 57) {
      return classifyAgentValue(base.slice(0, underscoreIndex));
    }
  }

  return AgentId.Unknown;
}

function readPredicate(
  pred: EnvPredicate,
  env: EnvLookup,
): readonly [string, string] | null {
  switch (pred.op) {
    case "nonempty": {
      const val = nonempty(env(pred.var));
      return val !== null ? [pred.var, val] : null;
    }
    case "nonblank": {
      const val = nonblank(env(pred.var));
      return val !== null ? [pred.var, val] : null;
    }
    case "exact": {
      const val = env(pred.var);
      return val !== undefined && val === pred.value ? [pred.var, val] : null;
    }
    case "trimmed_exact": {
      const val = nonempty(env(pred.var));
      return val !== null && val.trim() === pred.value ? [pred.var, val] : null;
    }
    case "contains": {
      const val = nonempty(env(pred.var));
      return val !== null && val.includes(pred.value) ? [pred.var, val] : null;
    }
    case "all": {
      const firstPred = pred.predicates[0];
      if (firstPred === undefined) {
        return null;
      }
      const first = readPredicate(firstPred, env);
      if (first === null) {
        return null;
      }
      for (let i = 1; i < pred.predicates.length; i++) {
        const sub = pred.predicates[i];
        if (sub === undefined || readPredicate(sub, env) === null) {
          return null;
        }
      }
      return first;
    }
  }
}

function matchesPredicate(pred: EnvPredicate, env: EnvLookup): boolean {
  return readPredicate(pred, env) !== null;
}

function refineAgent(
  id: AgentId,
  env: EnvLookup,
): { readonly id: AgentId; readonly signal: readonly [string, string] | null } {
  for (const ref of REFINEMENTS) {
    if (id === ref.from) {
      const matched = readPredicate(ref.predicate, env);
      if (matched !== null) {
        return { id: ref.to, signal: matched };
      }
    }
  }
  return { id, signal: null };
}

function sessionIdFor(id: AgentId, env: EnvLookup): string | null {
  const rules = AGENT_META[id].sessionVars;
  for (const pred of rules) {
    const matched = readPredicate(pred, env);
    if (matched !== null) {
      return matched[1];
    }
  }
  return null;
}

function buildAgent(id: AgentId, signal: Signal, env: EnvLookup): Agent {
  const { id: refinedId } = refineAgent(id, env);
  return new Agent({
    id: refinedId,
    name: AGENT_META[refinedId].name,
    signal,
    sessionId: sessionIdFor(refinedId, env),
    traceparent: nonblank(env(TRACEPARENT_VAR)),
  });
}

function getProcessEnv(): Record<string, string | undefined> {
  const g = globalThis as {
    process?: { env?: Record<string, string | undefined> };
  };
  return g.process?.env ?? {};
}

function readProcessEnv(name: string): string | undefined {
  const env = getProcessEnv();
  if (!HAS_OWN.call(env, name)) {
    return undefined;
  }
  const value = env[name];
  return typeof value === "string" ? value : undefined;
}

let cachedFsExistsSync: FileExistsFn | null | undefined;

function resolveFsExistsSync(): FileExistsFn | null {
  if (cachedFsExistsSync !== undefined) {
    return cachedFsExistsSync;
  }
  const g = globalThis as {
    process?: {
      getBuiltinModule?: (id: string) => unknown;
    };
    Deno?: {
      statSync?: (path: string) => unknown;
    };
  };

  // Node 20.16+ / 22.3+ / 24+ / 26+ (ESM & CJS) and compatible runtimes.
  if (typeof g.process?.getBuiltinModule === "function") {
    try {
      const fsMod = g.process.getBuiltinModule("node:fs") as
        | { existsSync?: FileExistsFn }
        | undefined;
      if (typeof fsMod?.existsSync === "function") {
        cachedFsExistsSync = fsMod.existsSync.bind(fsMod);
        return cachedFsExistsSync;
      }
    } catch {
      // Fall through to other runtime strategies.
    }
  }

  // CommonJS environments (e.g. Node 18 CJS).
  if (typeof require === "function") {
    try {
      const fsSpecifier = "node:" + "fs";
      const fsMod = require(fsSpecifier) as { existsSync?: FileExistsFn } | undefined;
      if (typeof fsMod?.existsSync === "function") {
        cachedFsExistsSync = fsMod.existsSync.bind(fsMod);
        return cachedFsExistsSync;
      }
    } catch {
      // Fall through to other runtime strategies.
    }
  }

  // Deno native fallback.
  if (typeof g.Deno?.statSync === "function") {
    const statSync = g.Deno.statSync;
    cachedFsExistsSync = (path: string): boolean => {
      try {
        statSync(path);
        return true;
      } catch {
        return false;
      }
    };
    return cachedFsExistsSync;
  }

  cachedFsExistsSync = null;
  return null;
}

function defaultFileExists(path: string): boolean {
  const existsSync = resolveFsExistsSync();
  if (existsSync === null) {
    return false;
  }
  try {
    return existsSync(path);
  } catch {
    return false;
  }
}

function toEnvLookup(source: EnvSource): EnvLookup {
  if (typeof source === "function") {
    return (name: string): string | undefined => {
      const val = source(name);
      return typeof val === "string" ? val : undefined;
    };
  }
  if (
    source instanceof Map ||
    (typeof (source as ReadonlyMap<string, string | undefined>).get === "function" &&
      typeof (source as ReadonlyMap<string, string | undefined>).has === "function")
  ) {
    const map = source as ReadonlyMap<string, string | undefined>;
    return (name: string): string | undefined => {
      const val = map.get(name);
      return typeof val === "string" ? val : undefined;
    };
  }
  const record = source as Readonly<Record<string, string | undefined>>;
  return (name: string): string | undefined => {
    if (!HAS_OWN.call(record, name)) {
      return undefined;
    }
    const val = record[name];
    return typeof val === "string" ? val : undefined;
  };
}

/** Returns all known `AgentId` values, excluding `AgentId.Unknown`. */
export function allAgentIds(): readonly KnownAgentId[] {
  return ALL_AGENT_IDS;
}

/** Returns the human-readable display name for `id` (e.g. `"Claude Code"`). */
export function agentName(id: AgentId): string {
  return AGENT_META[id].name;
}

/**
 * Returns all generic `AI_AGENT`/`AGENT` names accepted for `id`, starting with
 * its canonical slug (or an empty array for `AgentId.Unknown`).
 */
export function agentAliases(id: AgentId): readonly string[] {
  return AGENT_META[id].aliases;
}

/** Type guard returning `true` if `id` is a specific known agent (not `AgentId.Unknown`). */
export function isKnownAgentId(id: AgentId): id is KnownAgentId {
  return id !== AgentId.Unknown;
}

/** Returns `true` if `id` has at least one supported subprocess `sessionId` rule. */
export function hasSessionIdSupport(id: AgentId): boolean {
  return AGENT_META[id].sessionVars.length > 0;
}

/**
 * Parses a canonical slug, known alias, or `"unknown"` (case-insensitive,
 * trimmed) into an `AgentId`, or returns `null` if unrecognized.
 */
export function parseAgentId(value: string): AgentId | null {
  const trimmed = value.trim();
  if (toAsciiLowerCase(trimmed) === AgentId.Unknown) {
    return AgentId.Unknown;
  }
  const id = classifyAgentValue(trimmed);
  return isKnownAgentId(id) ? id : null;
}

/**
 * Classifies a generic `AI_AGENT`/`AGENT`-style value (including `@version` and
 * `_<digit>...` suffixes), returning a `KnownAgentId` or `null` otherwise.
 */
export function agentIdFromGenericEnv(value: string): KnownAgentId | null {
  const id = classifyGenericValue(value);
  return isKnownAgentId(id) ? id : null;
}

/**
 * Configurable detector builder for live processes, captured environment maps,
 * or sandboxed/browser/edge environments without filesystem access.
 */
export class Detector {
  private readonly env: EnvLookup;
  private readonly fileExists: FileExistsFn;

  private constructor(env: EnvLookup, fileExists: FileExistsFn) {
    this.env = env;
    this.fileExists = fileExists;
  }

  /** Creates a detector inspecting the live process environment and filesystem. */
  static process(): Detector {
    return new Detector(readProcessEnv, defaultFileExists);
  }

  /**
   * Creates a detector backed by `env` (an object record, `Map`, or lookup
   * function) with filesystem checks disabled by default.
   */
  static fromEnv(env: EnvSource): Detector {
    return new Detector(toEnvLookup(env), () => false);
  }

  /** Returns a new detector with all filesystem marker checks disabled. */
  noFilesystem(): Detector {
    return new Detector(this.env, () => false);
  }

  /** Returns a new detector with a custom filesystem existence predicate. */
  withFileExists(fn: (path: string) => boolean): Detector {
    return new Detector(this.env, fn);
  }

  /** Fast-path boolean check: returns `true` if any AI agent signal is present. */
  isAiAgent(): boolean {
    for (const varName of GENERIC_VARS) {
      const value = genericValue(this.env(varName));
      if (value !== null) {
        const id = classifyGenericValue(value);
        if (isKnownAgentId(id) || varName === "AI_AGENT" || isTruthy(value)) {
          return true;
        }
      }
    }
    for (const rule of RULES) {
      if (matchesPredicate(rule.predicate, this.env)) {
        return true;
      }
    }
    for (const fsRule of FILE_SIGNALS) {
      if (this.fileExists(fsRule.path)) {
        return true;
      }
    }
    return false;
  }

  /** Detects the primary AI agent, or returns `null` when none is detected. */
  detect(): Agent | null {
    let genericFallback: Agent | null = null;
    for (const varName of GENERIC_VARS) {
      const value = genericValue(this.env(varName));
      if (value !== null) {
        const id = classifyGenericValue(value);
        if (!isKnownAgentId(id) && varName === "AGENT" && !isTruthy(value)) {
          continue;
        }
        const agent = buildAgent(
          id,
          { type: "env", name: varName, value },
          this.env,
        );
        if (isKnownAgentId(id)) {
          return agent;
        }
        if (genericFallback === null) {
          genericFallback = agent;
        }
      }
    }

    for (const rule of RULES) {
      const matched = readPredicate(rule.predicate, this.env);
      if (matched !== null) {
        return buildAgent(
          rule.agent,
          { type: "env", name: matched[0], value: matched[1] },
          this.env,
        );
      }
    }

    for (const fsRule of FILE_SIGNALS) {
      if (this.fileExists(fsRule.path)) {
        return buildAgent(fsRule.agent, { type: "file", path: fsRule.path }, this.env);
      }
    }

    return genericFallback;
  }

  /** Detects all distinct AI agents present, in priority order. */
  detectAll(): Agent[] {
    return [...this.explain().matches];
  }

  /**
   * Runs full diagnostic detection, including secondary signals, refinements,
   * and ignored near-miss environment variables.
   */
  explain(): DetectionReport {
    const matches: Agent[] = [];
    const signals: MatchedSignal[] = [];
    const ignored: IgnoredSignal[] = [];
    const fallbacks: Array<{ readonly agent: Agent; readonly sig: MatchedSignal }> = [];

    const pushAgent = (id: AgentId, signal: Signal, kind: SignalKind): void => {
      const { id: refinedId, signal: refinementSig } = refineAgent(id, this.env);
      const refined = new Agent({
        id: refinedId,
        name: AGENT_META[refinedId].name,
        signal,
        sessionId: sessionIdFor(refinedId, this.env),
        traceparent: nonblank(this.env(TRACEPARENT_VAR)),
      });
      signals.push({ agent: id, signal, kind });
      if (refinementSig !== null) {
        signals.push({
          agent: refinedId,
          signal: { type: "env", name: refinementSig[0], value: refinementSig[1] },
          kind: "refinement",
        });
      }
      if (!matches.some((existing) => existing.id === refined.id)) {
        matches.push(refined);
      }
    };

    // 1. Generic AI_AGENT / AGENT
    for (const varName of GENERIC_VARS) {
      const raw = this.env(varName);
      if (raw !== undefined) {
        if (raw.trim().length === 0) {
          ignored.push({
            name: varName,
            value: raw,
            reason: "blank generic value",
          });
          continue;
        }
        if (isFalsy(raw)) {
          ignored.push({
            name: varName,
            value: raw,
            reason: "explicitly falsy generic value",
          });
          continue;
        }
        const id = classifyGenericValue(raw);
        if (isKnownAgentId(id)) {
          pushAgent(id, { type: "env", name: varName, value: raw }, "generic");
        } else if (varName === "AGENT" && !isTruthy(raw)) {
          ignored.push({
            name: varName,
            value: raw,
            reason: "unrecognized legacy AGENT value",
          });
        } else {
          const signal: Signal = { type: "env", name: varName, value: raw };
          const agent = buildAgent(AgentId.Unknown, signal, this.env);
          fallbacks.push({
            agent,
            sig: {
              agent: AgentId.Unknown,
              signal,
              kind: "generic_fallback",
            },
          });
        }
      }
    }

    // 2. Unified declarative RULES
    for (const rule of RULES) {
      const matched = readPredicate(rule.predicate, this.env);
      if (matched !== null) {
        pushAgent(
          rule.agent,
          { type: "env", name: matched[0], value: matched[1] },
          "tool_env",
        );
      }
    }

    // 3. Filesystem markers
    for (const fsRule of FILE_SIGNALS) {
      if (this.fileExists(fsRule.path)) {
        pushAgent(fsRule.agent, { type: "file", path: fsRule.path }, "file");
      }
    }

    // 4. Generic fallbacks (only become primary when no specific rule matched)
    for (const { agent, sig } of fallbacks) {
      signals.push(sig);
      if (matches.length === 0) {
        matches.push(agent);
      }
    }

    // 5. Near-miss diagnostics for guarded / compound rules
    for (const nm of NEAR_MISSES) {
      const matched = readPredicate(nm.when, this.env);
      if (matched !== null && !matchesPredicate(nm.unless, this.env)) {
        ignored.push({
          name: matched[0],
          value: matched[1],
          reason: nm.reason,
        });
      }
    }

    return {
      primary: matches[0] ?? null,
      matches,
      signals,
      ignored,
    };
  }
}

/** Returns `true` if any AI agent signal is present in the live process. */
export function isAiAgent(): boolean {
  return Detector.process().isAiAgent();
}

/** Detects the primary AI agent in the live process, or returns `null`. */
export function detect(): Agent | null {
  return Detector.process().detect();
}

/** Detects all distinct AI agents present in the live process, in priority order. */
export function detectAll(): Agent[] {
  return Detector.process().detectAll();
}

/** Runs full diagnostic detection on the live process. */
export function explain(): DetectionReport {
  return Detector.process().explain();
}

/**
 * Returns all environment variable names consulted during detection (including
 * generic vars, tool rules, session IDs, and `TRACEPARENT`).
 */
export function detectionEnvVars(): readonly string[] {
  return [...DETECTION_ENV_VARS];
}

/**
 * Returns a clean copy of `env` (defaulting to `process.env`) with AI agent
 * detection and session environment variables removed, preserving standard
 * shell variables (`PATH`, `HOME`, `USER`, `TMPDIR`, etc.) and stripping
 * `undefined` entries.
 */
export function scrubEnv(
  env?: Readonly<Record<string, string | undefined>>,
): Record<string, string> {
  const source = env ?? getProcessEnv();
  const out: Record<string, string> = {};
  for (const key of Object.keys(source)) {
    const value = source[key];
    if (typeof value === "string") {
      out[key] = value;
    }
  }
  for (const varName of DETECTION_ENV_VARS) {
    if (!SHARED_AMBIENT_VAR_SET.has(varName)) {
      delete out[varName];
    }
  }
  const lookup = toEnvLookup(source);
  for (const cond of SCRUB_CONDITIONAL_REMOVALS) {
    if (matchesPredicate(cond.predicate, lookup)) {
      delete out[cond.var];
    }
  }
  return out;
}

/**
 * Scrubs inherited AI agent markers from `env` (via `scrubEnv`) and sets
 * `AI_AGENT` to `id`'s canonical slug so a child or simulated environment sees
 * a clean, deterministic agent identity.
 */
export function impersonateEnv(
  id: AgentId,
  env?: Readonly<Record<string, string | undefined>>,
): Record<string, string> {
  const out = scrubEnv(env);
  const genericPrimary = GENERIC_VARS[0];
  if (genericPrimary !== undefined) {
    out[genericPrimary] = id;
  }
  return out;
}
