//! Detect whether the current process is being invoked by an AI coding agent,
//! and identify which one.
//!
//! Detection order:
//! 1. The standard `AI_AGENT` (agentsmd/agents.md#136), then the legacy
//!    `AGENT`, when their value names a known agent.
//! 2. Tool-specific env vars (`CLAUDECODE`, `CURSOR_AGENT`, ...).
//! 3. Filesystem signals (e.g. `/opt/.devin`).
//! 4. An unknown `AI_AGENT` name, or a bare true `AI_AGENT`/`AGENT` value
//!    (e.g. `AGENT=1`), as a last resort, resolving to [`AgentId::Unknown`].
//!    An unknown `AGENT` name is ignored: the name is too generic to trust.
//!
//! Blank generic values and the trimmed, case-insensitive values `0`, `false`,
//! `no`, and `off` are ignored. They do not disable other detection rules.
//!
//! Markers provide cooperative attribution and can be inherited. A match does
//! not prove that a model initiated this particular command, and no match does
//! not prove a human caller. See the [detection reference] for supported
//! harnesses, marker predicates, aliases, and exclusions.
//!
//! [detection reference]: https://github.com/sdairs/is-ai-agent/blob/main/docs/detection.md#detection-order
//!
//! ```no_run
//! if is_ai_agent::is_ai_agent() {
//!     // emit structured output
//! }
//!
//! if let Some(agent) = is_ai_agent::detect() {
//!     eprintln!("running under {}", agent.name);
//! }
//! ```

#![cfg_attr(not(feature = "std"), no_std)]
#![forbid(unsafe_code)]
#![warn(missing_docs)]

extern crate alloc;

use alloc::borrow::ToOwned;
use alloc::collections::BTreeMap;
use alloc::format;
use alloc::string::String;
use alloc::vec::Vec;
use core::fmt;
use core::str::FromStr;

#[cfg(feature = "std")]
use std::collections::HashMap;
#[cfg(feature = "std")]
use std::env;
#[cfg(feature = "std")]
use std::hash::BuildHasher;
#[cfg(feature = "std")]
use std::path::Path;
#[cfg(feature = "std")]
use std::process::Command;

mod generated;

pub use generated::AgentId;
use generated::{
    DETECTION_ENV_VARS, FALSY_VALUES, FILE_SIGNALS, GENERIC_VARS, NEAR_MISSES, REFINEMENTS, RULES,
    SCRUB_CONDITIONAL_REMOVALS, SHARED_AMBIENT_VARS, TRACEPARENT_VAR, TRUTHY_VALUES,
    classify_agent_value,
};

/// A detected AI agent and the signal that revealed it.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct Agent {
    /// Canonical identifier for the detected agent.
    pub id: AgentId,
    /// Human-readable display name for the detected agent (e.g. `"Claude Code"`).
    pub name: &'static str,
    /// The primary environment variable or filesystem signal that triggered detection.
    pub signal: Signal,
    /// Opaque correlation ID for the detected harness, read on each call.
    /// Pair it with [`AgentId`]; its lifetime and namespace depend on the
    /// harness. `None` when no supported source is present.
    ///
    /// Codex returns `CODEX_THREAD_ID`, never the root `CODEX_SESSION_ID`.
    /// Claude tool/hook children track `/clear`; a long-lived MCP server can
    /// retain its startup ID. Cursor trace and Warp run IDs have no guaranteed
    /// conversation-wide scope. See the [session reference] for each source.
    ///
    /// [session reference]: https://github.com/sdairs/is-ai-agent/blob/main/docs/detection.md#session-id
    pub session_id: Option<String>,
    /// Raw [W3C Trace Context] `TRACEPARENT` from the environment, suitable for
    /// forwarding downstream. It may be inherited and does not establish
    /// agent identity. Use [`Agent::trace_id`] for the trace-id correlation key.
    ///
    /// [W3C Trace Context]: https://www.w3.org/TR/trace-context/#traceparent-header
    pub traceparent: Option<String>,
}

impl Agent {
    /// Returns `true` if this agent has a specific known identity (i.e. not
    /// [`AgentId::Unknown`]).
    pub const fn is_known(&self) -> bool {
        self.id.is_known()
    }

    /// Returns `true` if this agent's [`AgentId`] matches `id`.
    pub fn is(&self, id: AgentId) -> bool {
        self.id == id
    }

    /// Returns the session ID namespaced with the canonical agent slug
    /// (`"<slug>:<session_id>"`), avoiding collisions when correlating sessions
    /// across multiple harnesses.
    pub fn scoped_session_id(&self) -> Option<String> {
        let session = self.session_id.as_deref()?;
        Some(format!("{}:{session}", self.id.as_str()))
    }

    /// The 32-hex-digit trace-id extracted from [`Agent::traceparent`], i.e.
    /// the correlation key shared by every span in the trace. `None` when no
    /// `traceparent` is present or it isn't a well-formed W3C value.
    pub fn trace_id(&self) -> Option<&str> {
        parse_traceparent(self.traceparent.as_deref()?).map(|tp| tp.trace_id)
    }

    /// The 16-hex-digit parent-id (span-id) extracted from [`Agent::traceparent`].
    /// `None` when no `traceparent` is present or it isn't a well-formed W3C value.
    pub fn parent_id(&self) -> Option<&str> {
        parse_traceparent(self.traceparent.as_deref()?).map(|tp| tp.parent_id)
    }

    /// Whether the W3C Trace Context `sampled` flag (bit 0 of `trace-flags`) is
    /// set in [`Agent::traceparent`]. `None` when no valid `traceparent` is present.
    pub fn trace_sampled(&self) -> Option<bool> {
        parse_traceparent(self.traceparent.as_deref()?).map(|tp| tp.flags & 0x01 != 0)
    }
}

struct ParsedTraceParent<'a> {
    trace_id: &'a str,
    parent_id: &'a str,
    flags: u8,
}

fn parse_traceparent(raw: &str) -> Option<ParsedTraceParent<'_>> {
    // W3C Trace Context: version "-" trace-id "-" parent-id "-" trace-flags
    // (future versions != "00" may append additional "-" delimited fields).
    let mut parts = raw.split('-');
    let version = parts.next()?;
    let trace_id = parts.next()?;
    let parent_id = parts.next()?;
    let flags_str = parts.next()?;
    if version == "00" && parts.next().is_some() {
        return None;
    }
    let valid = is_lower_hex(version, 2)
        && version != "ff"
        && is_lower_hex(trace_id, 32)
        && trace_id.bytes().any(|b| b != b'0')
        && is_lower_hex(parent_id, 16)
        && parent_id.bytes().any(|b| b != b'0')
        && is_lower_hex(flags_str, 2);
    if !valid {
        return None;
    }
    let flags = u8::from_str_radix(flags_str, 16).ok()?;
    Some(ParsedTraceParent {
        trace_id,
        parent_id,
        flags,
    })
}

fn is_lower_hex(value: &str, expected_len: usize) -> bool {
    value.len() == expected_len
        && value
            .bytes()
            .all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

// Predicate primitives used by generated `RULES`, `REFINEMENTS`, `NEAR_MISSES`,
// `SCRUB_CONDITIONAL_REMOVALS`, and per-agent `session_rules`.
#[derive(Clone, Copy)]
pub(crate) enum EnvPredicate {
    Nonempty(&'static str),
    Nonblank(&'static str),
    Exact(&'static str, &'static str),
    TrimmedExact(&'static str, &'static str),
    Contains(&'static str, &'static str),
    /// Matches only when every predicate in the slice matches; reports the
    /// first predicate as the primary signal.
    All(&'static [EnvPredicate]),
}

impl EnvPredicate {
    fn read<E>(self, env: &E) -> Option<(&'static str, String)>
    where
        E: Fn(&str) -> Option<String>,
    {
        match self {
            Self::Nonempty(name) => Some((name, nonempty(env(name))?)),
            Self::Nonblank(name) => Some((name, nonblank(env(name))?)),
            Self::Exact(name, expected) => Some((name, env(name).filter(|v| v == expected)?)),
            Self::TrimmedExact(name, expected) => {
                Some((name, nonempty(env(name)).filter(|v| v.trim() == expected)?))
            }
            Self::Contains(name, needle) => {
                Some((name, nonempty(env(name)).filter(|v| v.contains(needle))?))
            }
            Self::All(preds) => {
                let first = preds.first()?.read(env)?;
                for pred in &preds[1..] {
                    pred.read(env)?;
                }
                Some(first)
            }
        }
    }

    fn matches<E>(self, env: &E) -> bool
    where
        E: Fn(&str) -> Option<String>,
    {
        self.read(env).is_some()
    }
}

impl fmt::Display for AgentId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

impl AsRef<str> for AgentId {
    fn as_ref(&self) -> &str {
        self.as_str()
    }
}

/// Error returned when parsing an [`AgentId`] from a string fails.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ParseAgentIdError {
    input: String,
}

impl ParseAgentIdError {
    /// The unrecognized input string that failed to parse.
    pub fn input(&self) -> &str {
        &self.input
    }
}

impl fmt::Display for ParseAgentIdError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "unknown AI agent identifier '{}'", self.input)
    }
}

impl core::error::Error for ParseAgentIdError {}

impl FromStr for AgentId {
    type Err = ParseAgentIdError;

    /// Parses a canonical slug, known alias, or `"unknown"` (case-insensitive,
    /// trimmed) into an [`AgentId`].
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        let trimmed = s.trim();
        if trimmed.eq_ignore_ascii_case("unknown") {
            return Ok(AgentId::Unknown);
        }
        let id = classify_agent_value(trimmed);
        if id.is_known() {
            Ok(id)
        } else {
            Err(ParseAgentIdError {
                input: s.to_owned(),
            })
        }
    }
}

/// What signal triggered the detection.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Signal {
    /// An environment variable matched a detection rule.
    EnvVar {
        /// Environment variable name.
        name: &'static str,
        /// Observed environment variable value.
        value: String,
    },
    /// A marker file existed on the filesystem.
    File {
        /// Filesystem path that matched.
        path: &'static str,
    },
}

impl fmt::Display for Signal {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Signal::EnvVar { name, value } => write!(f, "env {name}={value}"),
            Signal::File { path } => write!(f, "file {path}"),
        }
    }
}

/// Classification of how a signal contributed to a [`DetectionReport`].
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum SignalKind {
    /// Known agent identity asserted via `AI_AGENT` or `AGENT`.
    Generic,
    /// Refinement marker (e.g. `CLAUDE_CODE_IS_COWORK` refining `ClaudeCode` to `Cowork`).
    Refinement,
    /// Tool-specific environment variable or compound rule.
    ToolEnv,
    /// Filesystem marker check (e.g. `/opt/.devin`).
    File,
    /// Fallback generic signal (`AGENT=1`, `AI_AGENT=true`, or unknown `AI_AGENT` name).
    GenericFallback,
}

/// A single matching signal captured during [`explain`] / [`explain_with`].
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct MatchedSignal {
    /// Agent identified by this signal.
    pub agent: AgentId,
    /// The matched signal.
    pub signal: Signal,
    /// Role of this signal in the detection precedence hierarchy.
    pub kind: SignalKind,
}

/// A notable environment variable that was inspected and intentionally ignored.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct IgnoredSignal {
    /// Environment variable name.
    pub name: &'static str,
    /// Observed environment variable value.
    pub value: String,
    /// Short explanation of why the signal did not establish identity.
    pub reason: &'static str,
}

/// Full diagnostic output from [`explain`] / [`explain_with`].
#[derive(Debug, Clone, PartialEq, Eq)]
#[non_exhaustive]
pub struct DetectionReport {
    /// The winning agent (identical to [`detect`] / [`detect_with`]).
    pub primary: Option<Agent>,
    /// All distinct agents detected in priority order, starting with `primary`
    /// when present. Useful for surfacing nested agents (e.g. Claude Code
    /// running inside Cursor).
    pub matches: Vec<Agent>,
    /// Every individual signal that matched, in evaluation order, including
    /// refinements and secondary signals.
    pub signals: Vec<MatchedSignal>,
    /// Notable inspected environment variables that were ignored (e.g. falsy
    /// `AGENT=false`, unknown legacy `AGENT`, or incomplete compound rules).
    pub ignored: Vec<IgnoredSignal>,
}

/// Source of environment variables for [`Detector`].
pub trait EnvSource {
    /// Look up an environment variable by name.
    fn get_env(&self, name: &str) -> Option<String>;
}

impl<F> EnvSource for F
where
    F: Fn(&str) -> Option<String>,
{
    fn get_env(&self, name: &str) -> Option<String> {
        self(name)
    }
}

impl EnvSource for BTreeMap<String, String> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).cloned()
    }
}

impl EnvSource for &BTreeMap<String, String> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).cloned()
    }
}

impl EnvSource for BTreeMap<&str, &str> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).map(|v| (*v).to_owned())
    }
}

impl EnvSource for &BTreeMap<&str, &str> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).map(|v| (*v).to_owned())
    }
}

#[cfg(feature = "std")]
impl<S: BuildHasher> EnvSource for HashMap<String, String, S> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).cloned()
    }
}

#[cfg(feature = "std")]
impl<S: BuildHasher> EnvSource for &HashMap<String, String, S> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).cloned()
    }
}

#[cfg(feature = "std")]
impl<S: BuildHasher> EnvSource for HashMap<&str, &str, S> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).map(|v| (*v).to_owned())
    }
}

#[cfg(feature = "std")]
impl<S: BuildHasher> EnvSource for &HashMap<&str, &str, S> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.get(name).map(|v| (*v).to_owned())
    }
}

impl EnvSource for [(&str, &str)] {
    fn get_env(&self, name: &str) -> Option<String> {
        self.iter()
            .find(|(k, _)| *k == name)
            .map(|(_, v)| (*v).to_owned())
    }
}

impl EnvSource for &[(&str, &str)] {
    fn get_env(&self, name: &str) -> Option<String> {
        (*self).get_env(name)
    }
}

impl<const N: usize> EnvSource for [(&str, &str); N] {
    fn get_env(&self, name: &str) -> Option<String> {
        self.as_slice().get_env(name)
    }
}

impl<const N: usize> EnvSource for &[(&str, &str); N] {
    fn get_env(&self, name: &str) -> Option<String> {
        self.as_slice().get_env(name)
    }
}

impl EnvSource for [(String, String)] {
    fn get_env(&self, name: &str) -> Option<String> {
        self.iter().find(|(k, _)| k == name).map(|(_, v)| v.clone())
    }
}

impl EnvSource for &[(String, String)] {
    fn get_env(&self, name: &str) -> Option<String> {
        (*self).get_env(name)
    }
}

impl EnvSource for Vec<(String, String)> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.as_slice().get_env(name)
    }
}

impl EnvSource for &Vec<(String, String)> {
    fn get_env(&self, name: &str) -> Option<String> {
        self.as_slice().get_env(name)
    }
}

/// Process environment source used by [`Detector::process`].
#[cfg(feature = "std")]
#[derive(Debug, Clone, Copy, Default)]
pub struct ProcessEnv;

#[cfg(feature = "std")]
impl EnvSource for ProcessEnv {
    fn get_env(&self, name: &str) -> Option<String> {
        env::var_os(name).map(|v| v.to_string_lossy().into_owned())
    }
}

/// Configurable detector builder for live processes, captured maps/slices, or
/// sandboxed environments without filesystem access.
///
/// ```
/// use is_ai_agent::{AgentId, Detector};
///
/// let agent = Detector::from_env([("CLAUDECODE", "1")]).detect().unwrap();
/// assert_eq!(agent.id, AgentId::ClaudeCode);
/// ```
pub struct Detector<E, F> {
    env: E,
    file_exists: F,
}

#[cfg(feature = "std")]
impl Detector<ProcessEnv, fn(&str) -> bool> {
    /// Creates a detector inspecting the live process environment and filesystem.
    pub fn process() -> Self {
        Self {
            env: ProcessEnv,
            file_exists: |path| Path::new(path).exists(),
        }
    }
}

impl<E: EnvSource> Detector<E, fn(&str) -> bool> {
    /// Creates a detector backed by `env` (a `HashMap`, `BTreeMap`, slice of
    /// `(key, value)` pairs, or closure) with filesystem checks disabled.
    pub fn from_env(env: E) -> Self {
        Self {
            env,
            file_exists: |_| false,
        }
    }
}

impl<E: EnvSource, F: Fn(&str) -> bool> Detector<E, F> {
    /// Disables all filesystem marker checks (e.g. `/opt/.devin`).
    pub fn no_filesystem(self) -> Detector<E, fn(&str) -> bool> {
        Detector {
            env: self.env,
            file_exists: |_| false,
        }
    }

    /// Replaces the filesystem existence predicate.
    pub fn with_file_exists<F2>(self, file_exists: F2) -> Detector<E, F2>
    where
        F2: Fn(&str) -> bool,
    {
        Detector {
            env: self.env,
            file_exists,
        }
    }

    /// Returns `true` if any AI agent signal is present.
    pub fn is_ai_agent(&self) -> bool {
        is_ai_agent_with(|name| self.env.get_env(name), &self.file_exists)
    }

    /// Detects the primary AI agent, if any.
    pub fn detect(&self) -> Option<Agent> {
        detect_with(|name| self.env.get_env(name), &self.file_exists)
    }

    /// Detects all distinct AI agents present, in priority order.
    pub fn detect_all(&self) -> Vec<Agent> {
        detect_all_with(|name| self.env.get_env(name), &self.file_exists)
    }

    /// Runs full diagnostic detection, including secondary signals and ignored
    /// near-miss environment variables.
    pub fn explain(&self) -> DetectionReport {
        explain_with(|name| self.env.get_env(name), &self.file_exists)
    }
}

/// Returns `true` if any AI agent signal is present.
#[cfg(feature = "std")]
pub fn is_ai_agent() -> bool {
    Detector::process().is_ai_agent()
}

/// Detect the primary AI agent, if any.
#[cfg(feature = "std")]
pub fn detect() -> Option<Agent> {
    Detector::process().detect()
}

/// Detect all distinct AI agents present in priority order (e.g. an outer
/// harness and a nested inner CLI).
#[cfg(feature = "std")]
pub fn detect_all() -> Vec<Agent> {
    Detector::process().detect_all()
}

/// Run full diagnostic detection on the live process, returning the winning
/// agent, all matched signals, and ignored near-miss env vars.
#[cfg(feature = "std")]
pub fn explain() -> DetectionReport {
    Detector::process().explain()
}

/// Fast-path boolean detection with injectable lookups; avoids reading session
/// IDs, `TRACEPARENT`, or Cowork refinement when only a boolean answer is needed.
fn is_ai_agent_with<E, F>(env: E, file_exists: F) -> bool
where
    E: Fn(&str) -> Option<String>,
    F: Fn(&str) -> bool,
{
    for &var in GENERIC_VARS {
        if let Some(value) = generic_value(env(var)) {
            let id = classify_generic_value(&value);
            if id.is_known() || var == "AI_AGENT" || is_truthy(&value) {
                return true;
            }
        }
    }
    if RULES.iter().any(|(pred, _)| pred.matches(&env)) {
        return true;
    }
    FILE_SIGNALS.iter().any(|&(path, _)| file_exists(path))
}

/// Detection with injectable lookups, useful for tests and for callers that
/// want to consult a captured environment instead of the live process.
pub fn detect_with<E, F>(env: E, file_exists: F) -> Option<Agent>
where
    E: Fn(&str) -> Option<String>,
    F: Fn(&str) -> bool,
{
    let make = |id: AgentId, signal: Signal| build_agent(id, signal, &env);

    // Known generic names override tool markers; Unknown waits for a specific
    // match. AI_AGENT is the agents.md standard and is read first; legacy
    // AGENT is too generic to treat an arbitrary value as an agent name, so
    // it only counts when it names a known agent or is a bare true value.
    let mut generic_fallback = None;
    for &var in GENERIC_VARS {
        if let Some(value) = generic_value(env(var)) {
            let id = classify_generic_value(&value);
            if !id.is_known() && var == "AGENT" && !is_truthy(&value) {
                continue;
            }
            let agent = make(id, Signal::EnvVar { name: var, value });
            if id.is_known() {
                return Some(agent);
            }
            if generic_fallback.is_none() {
                generic_fallback = Some(agent);
            }
        }
    }

    for &(rule, id) in RULES {
        if let Some((var, value)) = rule.read(&env) {
            return Some(make(id, Signal::EnvVar { name: var, value }));
        }
    }

    for &(path, id) in FILE_SIGNALS {
        if file_exists(path) {
            return Some(make(id, Signal::File { path }));
        }
    }

    generic_fallback
}

/// Multi-agent detection with injectable lookups, returning all distinct
/// detected agents in priority order.
pub fn detect_all_with<E, F>(env: E, file_exists: F) -> Vec<Agent>
where
    E: Fn(&str) -> Option<String>,
    F: Fn(&str) -> bool,
{
    explain_with(env, file_exists).matches
}

/// Full diagnostic detection with injectable lookups.
pub fn explain_with<E, F>(env: E, file_exists: F) -> DetectionReport
where
    E: Fn(&str) -> Option<String>,
    F: Fn(&str) -> bool,
{
    let mut matches: Vec<Agent> = Vec::new();
    let mut signals: Vec<MatchedSignal> = Vec::new();
    let mut ignored: Vec<IgnoredSignal> = Vec::new();
    let mut fallbacks: Vec<(Agent, MatchedSignal)> = Vec::new();

    let mut push_agent = |id: AgentId, signal: Signal, kind: SignalKind| {
        let (refined_id, refinement_sig) = refine_agent(id, &env);
        let refined = Agent {
            id: refined_id,
            name: refined_id.name(),
            signal: signal.clone(),
            session_id: session_id_for(refined_id, &env),
            traceparent: nonblank(env(TRACEPARENT_VAR)),
        };
        signals.push(MatchedSignal {
            agent: id,
            signal,
            kind,
        });
        if let Some((var, val)) = refinement_sig {
            signals.push(MatchedSignal {
                agent: refined_id,
                signal: Signal::EnvVar {
                    name: var,
                    value: val,
                },
                kind: SignalKind::Refinement,
            });
        }
        if !matches.iter().any(|existing| existing.id == refined.id) {
            matches.push(refined);
        }
    };

    // 1. Generic AI_AGENT / AGENT
    for &var in GENERIC_VARS {
        if let Some(raw) = env(var) {
            if raw.trim().is_empty() {
                ignored.push(IgnoredSignal {
                    name: var,
                    value: raw,
                    reason: "blank generic value",
                });
                continue;
            }
            if is_falsy(&raw) {
                ignored.push(IgnoredSignal {
                    name: var,
                    value: raw,
                    reason: "explicitly falsy generic value",
                });
                continue;
            }
            let id = classify_generic_value(&raw);
            if id.is_known() {
                push_agent(
                    id,
                    Signal::EnvVar {
                        name: var,
                        value: raw,
                    },
                    SignalKind::Generic,
                );
            } else if var == "AGENT" && !is_truthy(&raw) {
                ignored.push(IgnoredSignal {
                    name: var,
                    value: raw,
                    reason: "unrecognized legacy AGENT value",
                });
            } else {
                let signal = Signal::EnvVar {
                    name: var,
                    value: raw,
                };
                let agent = build_agent(AgentId::Unknown, signal.clone(), &env);
                fallbacks.push((
                    agent,
                    MatchedSignal {
                        agent: AgentId::Unknown,
                        signal,
                        kind: SignalKind::GenericFallback,
                    },
                ));
            }
        }
    }

    // 2. Unified declarative RULES
    for &(rule, id) in RULES {
        if let Some((var, value)) = rule.read(&env) {
            push_agent(id, Signal::EnvVar { name: var, value }, SignalKind::ToolEnv);
        }
    }

    // 3. Filesystem markers
    for &(path, id) in FILE_SIGNALS {
        if file_exists(path) {
            push_agent(id, Signal::File { path }, SignalKind::File);
        }
    }

    // 4. Generic fallbacks (only become primary when no specific rule matched)
    for (agent, sig) in fallbacks {
        signals.push(sig);
        if matches.is_empty() {
            matches.push(agent);
        }
    }

    // 5. Helpful near-miss diagnostics for guarded / compound rules
    collect_near_misses(&env, &mut ignored);

    let primary = matches.first().cloned();
    DetectionReport {
        primary,
        matches,
        signals,
        ignored,
    }
}

fn collect_near_misses<E>(env: &E, ignored: &mut Vec<IgnoredSignal>)
where
    E: Fn(&str) -> Option<String>,
{
    for &(when, unless, reason) in NEAR_MISSES {
        if let Some((name, value)) = when.read(env) {
            if !unless.matches(env) {
                ignored.push(IgnoredSignal {
                    name,
                    value,
                    reason,
                });
            }
        }
    }
}

fn refine_agent<E>(id: AgentId, env: &E) -> (AgentId, Option<(&'static str, String)>)
where
    E: Fn(&str) -> Option<String>,
{
    for &(from, to, pred) in REFINEMENTS {
        if id == from {
            if let Some(matched) = pred.read(env) {
                return (to, Some(matched));
            }
        }
    }
    (id, None)
}

fn build_agent<E>(id: AgentId, signal: Signal, env: &E) -> Agent
where
    E: Fn(&str) -> Option<String>,
{
    // Refine base identities when an overlay marker is present (e.g. Claude
    // Code driven by Anthropic's Cowork desktop app).
    let (id, _) = refine_agent(id, env);
    Agent {
        id,
        name: id.name(),
        signal,
        session_id: session_id_for(id, env),
        traceparent: nonblank(env(TRACEPARENT_VAR)),
    }
}

/// Resolve the session/thread/trace id the given agent exposes via env vars,
/// trying each candidate var in priority order.
fn session_id_for<E>(id: AgentId, env: &E) -> Option<String>
where
    E: Fn(&str) -> Option<String>,
{
    id.session_rules()
        .iter()
        .find_map(|rule| rule.read(env).map(|(_, value)| value))
}

/// Returns all environment variable names consulted during detection (including
/// generic vars, tool rules, session IDs, and `TRACEPARENT`).
pub fn detection_env_vars() -> Vec<&'static str> {
    DETECTION_ENV_VARS.to_vec()
}

/// Returns a copy of `env` with AI agent detection and session environment
/// variables removed while preserving standard shell variables (`PATH`, `HOME`,
/// `USER`, `TMPDIR`, etc.).
///
/// Shared variables such as `PS1`, `PROMPT_COMMAND`, `PAGER`, `AWS_EXECUTION_ENV`,
/// and `OR_APP_NAME` are removed only when their value matches an agent signal.
pub fn scrub_env(env: &BTreeMap<String, String>) -> BTreeMap<String, String> {
    let mut out = env.clone();
    for &var in DETECTION_ENV_VARS {
        if !SHARED_AMBIENT_VARS.contains(&var) {
            out.remove(var);
        }
    }
    let lookup = |name: &str| env.get(name).cloned();
    for &(var, pred) in SCRUB_CONDITIONAL_REMOVALS {
        if pred.matches(&lookup) {
            out.remove(var);
        }
    }
    out
}

/// Scrubs inherited AI agent markers from `env` (via [`scrub_env`]) and sets
/// `AI_AGENT` to `id`'s canonical slug so a child or simulated environment sees
/// a clean, deterministic agent identity.
pub fn impersonate_env(env: &BTreeMap<String, String>, id: AgentId) -> BTreeMap<String, String> {
    let mut out = scrub_env(env);
    out.insert(GENERIC_VARS[0].to_owned(), id.as_str().to_owned());
    out
}

/// Removes AI agent detection and session environment variables from `cmd`
/// while preserving standard shell variables (`PATH`, `HOME`, `USER`, `TMPDIR`,
/// etc.).
///
/// Shared variables such as `PS1`, `PROMPT_COMMAND`, `PAGER`, `AWS_EXECUTION_ENV`,
/// and `OR_APP_NAME` are removed only when the current process's value matches
/// an agent signal. Useful for CLI integration tests that run inside an AI
/// coding agent.
#[cfg(feature = "std")]
pub fn scrub_command(cmd: &mut Command) -> &mut Command {
    for &var in DETECTION_ENV_VARS {
        if !SHARED_AMBIENT_VARS.contains(&var) {
            cmd.env_remove(var);
        }
    }
    let lookup = |name: &str| env::var_os(name).map(|v| v.to_string_lossy().into_owned());
    for &(var, pred) in SCRUB_CONDITIONAL_REMOVALS {
        if pred.matches(&lookup) {
            cmd.env_remove(var);
        }
    }
    cmd
}

/// Scrubs inherited AI agent markers from `cmd` (via [`scrub_command`]) and sets
/// `AI_AGENT` to `id`'s canonical slug so the child process sees a clean,
/// deterministic agent environment.
#[cfg(feature = "std")]
pub fn impersonate_command(cmd: &mut Command, id: AgentId) -> &mut Command {
    scrub_command(cmd).env(GENERIC_VARS[0], id.as_str())
}

fn nonempty(v: Option<String>) -> Option<String> {
    v.filter(|s| !s.is_empty())
}

fn nonblank(v: Option<String>) -> Option<String> {
    v.filter(|s| !s.trim().is_empty())
}

fn is_falsy(value: &str) -> bool {
    let trimmed = value.trim();
    FALSY_VALUES
        .iter()
        .any(|&v| trimmed.eq_ignore_ascii_case(v))
}

fn generic_value(v: Option<String>) -> Option<String> {
    nonblank(v).filter(|s| !is_falsy(s))
}

/// Bare true value of a generic var, naming no particular agent.
fn is_truthy(value: &str) -> bool {
    let trimmed = value.trim();
    TRUTHY_VALUES
        .iter()
        .any(|&v| trimmed.eq_ignore_ascii_case(v))
}

/// Classify a generic `AGENT`/`AI_AGENT` value.
///
/// Checked in stages:
/// 1. Whole trimmed value (so vendor names containing underscores, such as
///    `github_copilot_vscode_agent`, match intact).
/// 2. Prefix before `@` (`name@version`, e.g. `v0@1.2.3` or
///    `github_copilot_vscode_agent@1.2.3`).
/// 3. Prefix before `_<digit>...` (`name_version_surface`, e.g.
///    `claude-code_2.1.0_cli`, `devin_3000-11-1_agent`). Requiring a leading
///    digit after `_` avoids mangling non-version underscore names like
///    `AGENT=pi_worker_1` or `AI_AGENT=grok_build`.
pub(crate) fn classify_generic_value(value: &str) -> AgentId {
    let trimmed = value.trim();
    let whole = classify_agent_value(trimmed);
    if whole.is_known() {
        return whole;
    }

    let base = match trimmed.split_once('@') {
        Some((head, _)) => {
            let by_at = classify_agent_value(head);
            if by_at.is_known() {
                return by_at;
            }
            head
        }
        None => trimmed,
    };

    let bytes = base.as_bytes();
    for (i, &b) in bytes.iter().enumerate() {
        if b == b'_' && bytes.get(i + 1).is_some_and(u8::is_ascii_digit) {
            return classify_agent_value(&base[..i]);
        }
    }

    AgentId::Unknown
}

#[cfg(feature = "serde")]
mod serde_impl {
    use super::{
        Agent, AgentId, DetectionReport, IgnoredSignal, MatchedSignal, Signal, SignalKind,
    };
    use core::fmt;
    use core::str::FromStr;
    use serde::de::{self, Deserializer, Visitor};
    use serde::ser::{SerializeStruct, Serializer};
    use serde::{Deserialize, Serialize};

    impl Serialize for AgentId {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            serializer.serialize_str(self.as_str())
        }
    }

    impl<'de> Deserialize<'de> for AgentId {
        fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
            struct AgentIdVisitor;

            impl Visitor<'_> for AgentIdVisitor {
                type Value = AgentId;

                fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
                    formatter.write_str("a canonical AI agent slug, alias, or \"unknown\"")
                }

                fn visit_str<E: de::Error>(self, value: &str) -> Result<Self::Value, E> {
                    AgentId::from_str(value).map_err(E::custom)
                }
            }

            deserializer.deserialize_str(AgentIdVisitor)
        }
    }

    impl Serialize for Signal {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            match self {
                Signal::EnvVar { name, value } => {
                    let mut state = serializer.serialize_struct("Signal", 3)?;
                    state.serialize_field("type", "env")?;
                    state.serialize_field("name", name)?;
                    state.serialize_field("value", value)?;
                    state.end()
                }
                Signal::File { path } => {
                    let mut state = serializer.serialize_struct("Signal", 2)?;
                    state.serialize_field("type", "file")?;
                    state.serialize_field("path", path)?;
                    state.end()
                }
            }
        }
    }

    impl Serialize for SignalKind {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            let label = match self {
                SignalKind::Generic => "generic",
                SignalKind::Refinement => "refinement",
                SignalKind::ToolEnv => "tool_env",
                SignalKind::File => "file",
                SignalKind::GenericFallback => "generic_fallback",
            };
            serializer.serialize_str(label)
        }
    }

    impl<'de> Deserialize<'de> for SignalKind {
        fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
            struct SignalKindVisitor;

            impl Visitor<'_> for SignalKindVisitor {
                type Value = SignalKind;

                fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
                    formatter.write_str(
                        "one of \"generic\", \"refinement\", \"tool_env\", \"file\", or \"generic_fallback\"",
                    )
                }

                fn visit_str<E: de::Error>(self, value: &str) -> Result<Self::Value, E> {
                    match value {
                        "generic" => Ok(SignalKind::Generic),
                        "refinement" => Ok(SignalKind::Refinement),
                        "tool_env" => Ok(SignalKind::ToolEnv),
                        "file" => Ok(SignalKind::File),
                        "generic_fallback" => Ok(SignalKind::GenericFallback),
                        other => Err(E::unknown_variant(
                            other,
                            &[
                                "generic",
                                "refinement",
                                "tool_env",
                                "file",
                                "generic_fallback",
                            ],
                        )),
                    }
                }
            }

            deserializer.deserialize_str(SignalKindVisitor)
        }
    }

    impl Serialize for Agent {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            let mut state = serializer.serialize_struct("Agent", 5)?;
            state.serialize_field("id", &self.id)?;
            state.serialize_field("name", self.name)?;
            state.serialize_field("signal", &self.signal)?;
            state.serialize_field("session_id", &self.session_id)?;
            state.serialize_field("traceparent", &self.traceparent)?;
            state.end()
        }
    }

    impl Serialize for MatchedSignal {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            let mut state = serializer.serialize_struct("MatchedSignal", 3)?;
            state.serialize_field("agent", &self.agent)?;
            state.serialize_field("signal", &self.signal)?;
            state.serialize_field("kind", &self.kind)?;
            state.end()
        }
    }

    impl Serialize for IgnoredSignal {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            let mut state = serializer.serialize_struct("IgnoredSignal", 3)?;
            state.serialize_field("name", self.name)?;
            state.serialize_field("value", &self.value)?;
            state.serialize_field("reason", self.reason)?;
            state.end()
        }
    }

    impl Serialize for DetectionReport {
        fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            let mut state = serializer.serialize_struct("DetectionReport", 4)?;
            state.serialize_field("primary", &self.primary)?;
            state.serialize_field("matches", &self.matches)?;
            state.serialize_field("signals", &self.signals)?;
            state.serialize_field("ignored", &self.ignored)?;
            state.end()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use alloc::collections::BTreeSet;
    use alloc::string::ToString;

    fn env_from(pairs: &[(&str, &str)]) -> impl Fn(&str) -> Option<String> + use<> {
        let map: BTreeMap<String, String> = pairs
            .iter()
            .map(|(k, v)| ((*k).to_string(), (*v).to_string()))
            .collect();
        move |name| map.get(name).cloned()
    }

    #[test]
    fn returns_none_when_nothing_set() {
        let env = env_from(&[]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn agent_var_with_known_name_classifies() {
        let env = env_from(&[("AGENT", "goose")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Goose);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "AGENT",
                value: "goose".to_string()
            }
        );
    }

    #[test]
    fn agent_var_normalizes_case_and_aliases() {
        let env = env_from(&[("AGENT", "Claude-Code")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::ClaudeCode);
    }

    #[test]
    fn agent_var_with_truthy_value_is_unknown() {
        let env = env_from(&[("AGENT", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Unknown);
        assert_eq!(agent.name, "AI agent");
        assert!(!agent.is_known());
    }

    #[test]
    fn ai_agent_var_takes_priority_over_agent_var() {
        let env = env_from(&[
            ("AGENT", "goose"),
            ("AI_AGENT", "claude-code_2-1-284_agent"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::ClaudeCode);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "AI_AGENT",
                value: "claude-code_2-1-284_agent".to_string()
            }
        );
    }

    #[test]
    fn unknown_agent_var_name_is_ignored() {
        let env = env_from(&[("AGENT", "jenkins-build-01")]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn unknown_ai_agent_var_name_is_unknown() {
        let env = env_from(&[("AI_AGENT", "some-new-agent_1-0_cli")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Unknown);
    }

    #[test]
    fn unknown_ai_agent_name_outranks_truthy_agent_var() {
        let env = env_from(&[("AGENT", "1"), ("AI_AGENT", "some-new-agent")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "AI_AGENT",
                value: "some-new-agent".to_string()
            }
        );
    }

    #[test]
    fn agent_var_takes_priority_over_tool_var() {
        let env = env_from(&[("AGENT", "amp"), ("CLAUDECODE", "1")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Amp);
    }

    #[test]
    fn tool_var_falls_back_when_agent_unset() {
        let env = env_from(&[("CURSOR_AGENT", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Cursor);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "CURSOR_AGENT",
                value: "1".to_string()
            }
        );
    }

    #[test]
    fn empty_var_value_is_ignored() {
        let env = env_from(&[("AGENT", ""), ("CLAUDECODE", "1")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::ClaudeCode);
    }

    #[test]
    fn devin_marker_file_detected() {
        let env = env_from(&[]);
        let agent = detect_with(env, |p| p == "/opt/.devin").unwrap();
        assert_eq!(agent.id, AgentId::Devin);
        assert_eq!(
            agent.signal,
            Signal::File {
                path: "/opt/.devin"
            }
        );
    }

    #[test]
    fn env_vars_take_priority_over_files() {
        let env = env_from(&[("CLAUDECODE", "1")]);
        assert_eq!(detect_with(env, |_| true).unwrap().id, AgentId::ClaudeCode);
    }

    #[test]
    fn claude_code_sibling_vars_detected() {
        for var in [
            "CLAUDE_CODE_ENTRYPOINT",
            "CLAUDE_CODE_SESSION_ID",
            "CLAUDE_CODE_EXECPATH",
        ] {
            let env = env_from(&[(var, "x")]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, AgentId::ClaudeCode, "var={var}");
        }
    }

    #[test]
    fn ai_agent_var_with_known_name_classifies() {
        let env = env_from(&[("AI_AGENT", "crush")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Crush);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "AI_AGENT",
                value: "crush".to_string()
            }
        );
    }

    #[test]
    fn ai_agent_var_strips_version_suffixes() {
        let env = env_from(&[("AI_AGENT", "claude-code_2.1.0_cli")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::ClaudeCode);

        let env = env_from(&[("AI_AGENT", "goose@1.2.3")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Goose);

        let env = env_from(&[("AI_AGENT", "claude-code_2-1-201_agent")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::ClaudeCode);

        let env = env_from(&[("AI_AGENT", "claude_code_2-1-201_agent")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::ClaudeCode);

        let env = env_from(&[("AI_AGENT", "github_copilot_vscode_agent_1.2.3")]);
        assert_eq!(
            detect_with(env, |_| false).unwrap().id,
            AgentId::GitHubCopilot
        );
    }

    #[test]
    fn vscode_copilot_underscore_name_classifies_whole() {
        for val in [
            "github_copilot_vscode_agent",
            "github_copilot_app_agent",
            "github_copilot_cloud_agent",
            "github_copilot_vscode_agent@1.2.3",
        ] {
            let env = env_from(&[("AI_AGENT", val)]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, AgentId::GitHubCopilot, "val={val}");
        }
    }

    #[test]
    fn devin_cli_ai_agent_version_suffix_classifies() {
        let env = env_from(&[("AI_AGENT", "devin_3000-11-1_agent")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Devin);
    }

    #[test]
    fn non_version_underscore_names_do_not_split_into_short_aliases() {
        for val in [
            "pi_worker_1",
            "v0_staging",
            "oz_runner",
            "amp_ci",
            "dsh_node",
        ] {
            let env = env_from(&[("AGENT", val)]);
            assert!(detect_with(env, |_| false).is_none(), "AGENT={val}");
        }
        for val in ["grok_build", "cursor_cli"] {
            let env = env_from(&[("AI_AGENT", val)]);
            assert_eq!(
                detect_with(env, |_| false).unwrap().id,
                AgentId::Unknown,
                "AI_AGENT={val}"
            );
        }
    }

    #[test]
    fn v0_classified_with_and_without_version() {
        for val in ["v0", "v0@1.2.3"] {
            let env = env_from(&[("AI_AGENT", val)]);
            assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::V0);
        }
    }

    #[test]
    fn cowork_marker_refines_claude_code() {
        let env = env_from(&[("CLAUDECODE", "1"), ("CLAUDE_CODE_IS_COWORK", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Cowork);
        assert_eq!(agent.name, "Claude Cowork");

        let env = env_from(&[
            ("AI_AGENT", "claude-code_2-1-201_agent"),
            ("CLAUDE_CODE_IS_COWORK", "1"),
        ]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Cowork);
    }

    #[test]
    fn cowork_marker_alone_detected() {
        let env = env_from(&[("CLAUDE_CODE_IS_COWORK", "1")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Cowork);
    }

    #[test]
    fn cowork_shares_claude_code_session_id() {
        let env = env_from(&[
            ("CLAUDECODE", "1"),
            ("CLAUDE_CODE_IS_COWORK", "1"),
            ("CLAUDE_CODE_SESSION_ID", "s-1"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Cowork);
        assert_eq!(agent.session_id.as_deref(), Some("s-1"));
        assert_eq!(agent.scoped_session_id().as_deref(), Some("cowork:s-1"));
    }

    #[test]
    fn codebuddy_detected_with_session_id() {
        let env = env_from(&[("CODEBUDDY", "1"), ("CODEBUDDY_SESSION_ID", "cb-1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::CodeBuddy);
        assert_eq!(agent.session_id.as_deref(), Some("cb-1"));
    }

    #[test]
    fn codebuddy_falls_back_to_claude_session_mirror() {
        let env = env_from(&[("CODEBUDDY", "1"), ("CLAUDE_SESSION_ID", "cb-2")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::CodeBuddy);
        assert_eq!(agent.session_id.as_deref(), Some("cb-2"));
    }

    #[test]
    fn vecli_marker_outranks_gemini_cli_var() {
        let env = env_from(&[("VECLI_DIR", "/x"), ("GEMINI_CLI", "1")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::VeCli);
    }

    #[test]
    fn kiro_cli_detected_via_fifo_pair_and_prefers_explicit_agent_path() {
        let env = env_from(&[
            ("AGENT_CONTEXT_OUT", "/tmp/a"),
            ("AGENT_DISPLAY_OUT", "/tmp/b"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Kiro);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "AGENT_CONTEXT_OUT",
                value: "/tmp/a".to_string()
            }
        );

        let env = env_from(&[
            ("KIRO_AGENT_PATH", "/opt/kiro"),
            ("AGENT_CONTEXT_OUT", "/tmp/a"),
            ("AGENT_DISPLAY_OUT", "/tmp/b"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Kiro);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "KIRO_AGENT_PATH",
                value: "/opt/kiro".to_string()
            }
        );
    }

    #[test]
    fn kiro_fifo_var_alone_is_ignored() {
        for var in ["AGENT_CONTEXT_OUT", "AGENT_DISPLAY_OUT"] {
            let env = env_from(&[(var, "/tmp/a")]);
            assert!(detect_with(env, |_| false).is_none(), "var={var}");
        }
    }

    #[test]
    fn openhands_detected_via_prompt_marker() {
        for var in ["PS1", "PROMPT_COMMAND"] {
            let env = env_from(&[(var, "###PS1JSON###{\"pid\":1}###PS1END###")]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, AgentId::OpenHands, "var={var}");
        }
    }

    #[test]
    fn ordinary_prompt_vars_ignored() {
        let env = env_from(&[("PS1", "\\u@\\h \\w $ "), ("PROMPT_COMMAND", "history -a")]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn warp_run_id_doubles_as_session_id() {
        let env = env_from(&[("OZ_RUN_ID", "run-42")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Warp);
        assert_eq!(agent.session_id.as_deref(), Some("run-42"));
    }

    #[test]
    fn truthy_agent_var_defers_to_tool_vars() {
        let env = env_from(&[("AGENT", "1"), ("OPENCODE", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::OpenCode);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "OPENCODE",
                value: "1".to_string()
            }
        );
    }

    #[test]
    fn truthy_agent_var_defers_to_file_signals() {
        let env = env_from(&[("AGENT", "true")]);
        let agent = detect_with(env, |p| p == "/opt/.devin").unwrap();
        assert_eq!(agent.id, AgentId::Devin);
    }

    #[test]
    fn truthy_ai_agent_var_is_unknown_fallback() {
        let env = env_from(&[("AI_AGENT", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Unknown);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "AI_AGENT",
                value: "1".to_string()
            }
        );
    }

    #[test]
    fn amp_marker_outranks_claudecode_compat_var() {
        let env = env_from(&[("AMP_CURRENT_THREAD_ID", "t-1"), ("CLAUDECODE", "1")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Amp);
    }

    #[test]
    fn qwen_code_outranks_gemini_cli_var() {
        let env = env_from(&[("QWEN_CODE", "1"), ("GEMINI_CLI", "1")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::QwenCode);
    }

    #[test]
    fn full_agent_environments_resolve_to_expected_identity() {
        type Case = (
            &'static str,
            &'static [(&'static str, &'static str)],
            AgentId,
        );
        let cases: &[Case] = &[
            (
                "amp",
                &[
                    ("AGENT", "amp"),
                    ("AGENT_THREAD_ID", "T-1"),
                    ("AMP_CURRENT_THREAD_ID", "T-1"),
                    ("CLAUDECODE", "1"),
                ],
                AgentId::Amp,
            ),
            (
                "crush",
                &[("CRUSH", "1"), ("AGENT", "crush"), ("AI_AGENT", "crush")],
                AgentId::Crush,
            ),
            (
                "opencode",
                &[("AGENT", "1"), ("OPENCODE", "1"), ("OPENCODE_PID", "123")],
                AgentId::OpenCode,
            ),
            (
                "goose",
                &[("AGENT", "goose"), ("GOOSE_TERMINAL", "1")],
                AgentId::Goose,
            ),
            (
                "claude-code",
                &[
                    ("AI_AGENT", "claude-code_2-1-201_agent"),
                    ("CLAUDECODE", "1"),
                    ("CLAUDE_CODE_ENTRYPOINT", "cli"),
                    ("CLAUDE_CODE_SESSION_ID", "s-1"),
                ],
                AgentId::ClaudeCode,
            ),
            (
                "cowork",
                &[
                    ("AI_AGENT", "claude-code_2-1-201_agent"),
                    ("CLAUDECODE", "1"),
                    ("CLAUDE_CODE_ENTRYPOINT", "cli"),
                    ("CLAUDE_CODE_SESSION_ID", "s-1"),
                    ("CLAUDE_CODE_IS_COWORK", "1"),
                ],
                AgentId::Cowork,
            ),
            (
                "codebuddy",
                &[
                    ("CODEBUDDY", "1"),
                    ("CODEBUDDY_SESSION_ID", "cb-1"),
                    ("CODEBUDDY_PROJECT_DIR", "/p"),
                    ("CLAUDE_SESSION_ID", "cb-1"),
                    ("CLAUDE_PROJECT_DIR", "/p"),
                ],
                AgentId::CodeBuddy,
            ),
            (
                "qwen-code",
                &[
                    ("QWEN_CODE", "1"),
                    ("GEMINI_CLI", "1"),
                    ("QWEN_CODE_SESSION_ID", "q-1"),
                ],
                AgentId::QwenCode,
            ),
            (
                "vecli",
                &[("VECLI_DIR", "/x"), ("GEMINI_CLI", "1")],
                AgentId::VeCli,
            ),
            (
                "vscode-copilot",
                &[
                    ("AI_AGENT", "github_copilot_vscode_agent"),
                    ("COPILOT_AGENT", "1"),
                    ("TERM_PROGRAM", "vscode"),
                    ("GIT_PAGER", "cat"),
                ],
                AgentId::GitHubCopilot,
            ),
            (
                "cursor-cli",
                &[
                    ("CURSOR_AGENT", "1"),
                    ("CURSOR_EXTENSION_HOST_ROLE", "agent-exec"),
                    ("CURSOR_TRACE_ID", "t-1"),
                ],
                AgentId::CursorCli,
            ),
            (
                "grok-cli",
                &[("AGENT", "grok-cli"), ("CLAUDE_PROJECT_DIR", "/p")],
                AgentId::GrokCli,
            ),
        ];
        for (label, vars, expected) in cases {
            let env = env_from(vars);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, *expected, "fixture={label}");
        }
    }

    #[test]
    fn cowork_refinement_does_not_hijack_other_agents() {
        let env = env_from(&[
            ("AMP_CURRENT_THREAD_ID", "t-1"),
            ("CLAUDECODE", "1"),
            ("CLAUDE_CODE_IS_COWORK", "1"),
        ]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Amp);
    }

    #[test]
    fn claude_mirror_vars_alone_do_not_trigger_claude_code() {
        let env = env_from(&[("CLAUDE_SESSION_ID", "x"), ("CLAUDE_PROJECT_DIR", "/p")]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn truthy_agent_var_defers_to_special_cases() {
        let env = env_from(&[
            ("AGENT", "1"),
            ("AGENT_CONTEXT_OUT", "/tmp/a"),
            ("AGENT_DISPLAY_OUT", "/tmp/b"),
        ]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::Kiro);

        let env = env_from(&[("AGENT", "1"), ("PS1", "###PS1JSON###{}###PS1END###")]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::OpenHands);
    }

    #[test]
    fn new_tool_vars_detected() {
        for (var, expected) in [
            ("CRUSH", AgentId::Crush),
            ("QWEN_CODE", AgentId::QwenCode),
            ("IFLOW_CLI", AgentId::IflowCli),
            ("ROO_CODE_TASK_ID", AgentId::RooCode),
            ("CLINE_TASK_ID", AgentId::Cline),
            ("OPENCODE", AgentId::OpenCode),
            ("OPENCODE_PID", AgentId::OpenCode),
            ("OPENCODE_BIN_PATH", AgentId::OpenCode),
            ("OPENCODE_SERVER", AgentId::OpenCode),
            ("OPENCODE_APP_INFO", AgentId::OpenCode),
            ("OPENCODE_MODES", AgentId::OpenCode),
            ("CURSOR_SANDBOX", AgentId::CursorCli),
            ("CODEX_SANDBOX_NETWORK_DISABLED", AgentId::Codex),
            ("AMP_CURRENT_THREAD_ID", AgentId::Amp),
            ("COPILOT_AGENT_SESSION_ID", AgentId::GitHubCopilot),
            ("COPILOT_AGENT", AgentId::GitHubCopilot),
            ("COPILOT_CLI", AgentId::GitHubCopilot),
            ("COPILOT_AGENT_JOB_ID", AgentId::GitHubCopilot),
            ("ANTIGRAVITY_PROJECT_ID", AgentId::Antigravity),
            ("CODEBUDDY", AgentId::CodeBuddy),
            ("CLAUDE_CODE_IS_COWORK", AgentId::Cowork),
            ("OZ_RUN_ID", AgentId::Warp),
            ("PI_CODING_AGENT", AgentId::Pi),
            ("KIRO_AGENT_PATH", AgentId::Kiro),
            ("FIREBENDER_TERMINAL", AgentId::Firebender),
            ("VECLI_DIR", AgentId::VeCli),
            ("VECLI_SANDBOX", AgentId::VeCli),
        ] {
            let env = env_from(&[(var, "1")]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, expected, "var={var}");
        }
    }

    #[test]
    fn amazon_q_detected_via_aws_execution_env_substring() {
        let env = env_from(&[("AWS_EXECUTION_ENV", "AmazonQ-For-CLI Version/1.16.0")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::AmazonQCli);
    }

    #[test]
    fn aws_execution_env_without_amazon_q_ignored() {
        let env = env_from(&[("AWS_EXECUTION_ENV", "AWS_Lambda_nodejs22.x")]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn cursor_trace_id_with_pager_override_detected() {
        let env = env_from(&[
            ("CURSOR_TRACE_ID", "abc123"),
            ("PAGER", "head -n 10000 | cat"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Cursor);
        assert_eq!(
            agent.signal,
            Signal::EnvVar {
                name: "CURSOR_TRACE_ID",
                value: "abc123".to_string()
            }
        );

        // Legacy Cursor fallback must not shadow explicit modern CLIs.
        let env = env_from(&[
            ("CURSOR_TRACE_ID", "abc123"),
            ("PAGER", "head -n 10000 | cat"),
            ("CURSOR_SANDBOX", "1"),
        ]);
        assert_eq!(detect_with(env, |_| false).unwrap().id, AgentId::CursorCli);
    }

    #[test]
    fn cursor_trace_id_alone_is_interactive_not_agent() {
        let env = env_from(&[("CURSOR_TRACE_ID", "abc123")]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn cursor_agent_var_maps_to_generic_cursor() {
        let env = env_from(&[("CURSOR_AGENT", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Cursor);
        assert_eq!(agent.name, "Cursor");
    }

    #[test]
    fn cursor_cli_detected_via_extension_host_role() {
        let env = env_from(&[("CURSOR_EXTENSION_HOST_ROLE", "agent-exec")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::CursorCli);
    }

    #[test]
    fn cursor_extension_host_role_other_value_ignored() {
        let env = env_from(&[("CURSOR_EXTENSION_HOST_ROLE", "ui")]);
        assert!(detect_with(env, |_| false).is_none());
    }

    #[test]
    fn codex_alternate_signals_detected() {
        for var in ["CODEX_SANDBOX", "CODEX_CI", "CODEX_THREAD_ID"] {
            let env = env_from(&[(var, "1")]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, AgentId::Codex, "var={var}");
        }
    }

    #[test]
    fn antigravity_detected() {
        let env = env_from(&[("ANTIGRAVITY_AGENT", "1")]);
        assert_eq!(
            detect_with(env, |_| false).unwrap().id,
            AgentId::Antigravity
        );
    }

    #[test]
    fn removed_configuration_and_workspace_vars_do_not_detect() {
        for var in [
            "COPILOT_MODEL",
            "COPILOT_ALLOW_ALL",
            "COPILOT_GITHUB_TOKEN",
            "REPL_ID",
            "GROK_AGENT",
        ] {
            let env = env_from(&[(var, "synthetic-value")]);
            assert!(detect_with(env, |_| false).is_none(), "var={var}");
        }
    }

    #[test]
    fn claude_code_session_id_extracted() {
        let env = env_from(&[
            ("CLAUDECODE", "1"),
            (
                "CLAUDE_CODE_SESSION_ID",
                "c3bb91d6-b133-4b8f-8ef5-7b4824bf9e00",
            ),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::ClaudeCode);
        assert_eq!(
            agent.session_id.as_deref(),
            Some("c3bb91d6-b133-4b8f-8ef5-7b4824bf9e00")
        );
    }

    #[test]
    fn session_id_resolved_on_generic_var_path() {
        let env = env_from(&[
            ("AI_AGENT", "claude-code_2.1.179_agent"),
            ("CLAUDE_CODE_SESSION_ID", "abc"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::ClaudeCode);
        assert_eq!(agent.session_id.as_deref(), Some("abc"));
    }

    #[test]
    fn session_id_none_when_agent_has_no_session_var() {
        let env = env_from(&[("AGENT", "goose")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Goose);
        assert_eq!(agent.session_id, None);
    }

    #[test]
    fn session_id_none_when_var_absent() {
        let env = env_from(&[("CLAUDECODE", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::ClaudeCode);
        assert_eq!(agent.session_id, None);
    }

    #[test]
    fn codex_thread_id_is_session_id() {
        let env = env_from(&[("CODEX_THREAD_ID", "th-123")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Codex);
        assert_eq!(agent.session_id.as_deref(), Some("th-123"));
    }

    #[test]
    fn amp_session_id_prefers_current_thread_then_falls_back() {
        let env = env_from(&[("AMP_CURRENT_THREAD_ID", "T-primary")]);
        assert_eq!(
            detect_with(env, |_| false).unwrap().session_id.as_deref(),
            Some("T-primary")
        );

        let env = env_from(&[("AGENT", "amp"), ("AGENT_THREAD_ID", "T-fallback")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Amp);
        assert_eq!(agent.session_id.as_deref(), Some("T-fallback"));
    }

    #[test]
    fn qwen_code_session_id_extracted() {
        let env = env_from(&[("QWEN_CODE", "1"), ("QWEN_CODE_SESSION_ID", "q-1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::QwenCode);
        assert_eq!(agent.session_id.as_deref(), Some("q-1"));
    }

    #[test]
    fn cursor_trace_id_doubles_as_session_id() {
        let env = env_from(&[
            ("CURSOR_TRACE_ID", "trace-9"),
            ("PAGER", "head -n 10000 | cat"),
        ]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Cursor);
        assert_eq!(agent.session_id.as_deref(), Some("trace-9"));
    }

    #[test]
    fn copilot_session_id_extracted() {
        let env = env_from(&[("COPILOT_AGENT_SESSION_ID", "sess-7")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::GitHubCopilot);
        assert_eq!(agent.session_id.as_deref(), Some("sess-7"));
    }

    #[test]
    fn traceparent_surfaced_and_parsed() {
        let tp = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01";
        let env = env_from(&[("CLAUDECODE", "1"), ("TRACEPARENT", tp)]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.traceparent.as_deref(), Some(tp));
        assert_eq!(agent.trace_id(), Some("0af7651916cd43dd8448eb211c80319c"));
        assert_eq!(agent.parent_id(), Some("b7ad6b7169203331"));
        assert_eq!(agent.trace_sampled(), Some(true));

        let unsampled = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00";
        let agent = Detector::from_env([("CLAUDECODE", "1"), ("TRACEPARENT", unsampled)])
            .detect()
            .unwrap();
        assert_eq!(agent.trace_sampled(), Some(false));
    }

    #[test]
    fn traceparent_none_when_unset() {
        let env = env_from(&[("CLAUDECODE", "1")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.traceparent, None);
        assert_eq!(agent.trace_id(), None);
        assert_eq!(agent.parent_id(), None);
        assert_eq!(agent.trace_sampled(), None);
    }

    #[test]
    fn traceparent_read_for_any_detected_agent() {
        let tp = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01";
        let env = env_from(&[("AGENT", "goose"), ("TRACEPARENT", tp)]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.id, AgentId::Goose);
        assert_eq!(agent.traceparent.as_deref(), Some(tp));
    }

    #[test]
    fn trace_id_rejects_malformed_traceparent() {
        for bad in [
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
        ] {
            let env = env_from(&[("CLAUDECODE", "1"), ("TRACEPARENT", bad)]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.trace_id(), None, "traceparent={bad}");
            assert_eq!(agent.parent_id(), None, "traceparent={bad}");
            assert_eq!(agent.trace_sampled(), None, "traceparent={bad}");
        }
    }

    #[test]
    fn traceparent_whitespace_only_is_ignored_and_future_version_allowed() {
        let env = env_from(&[("CLAUDECODE", "1"), ("TRACEPARENT", "   \t ")]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.traceparent, None);
        assert_eq!(agent.trace_id(), None);

        let future_tp = "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra";
        let env = env_from(&[("CLAUDECODE", "1"), ("TRACEPARENT", future_tp)]);
        let agent = detect_with(env, |_| false).unwrap();
        assert_eq!(agent.trace_id(), Some("0af7651916cd43dd8448eb211c80319c"));
    }

    #[test]
    fn as_str_returns_url_safe_slug() {
        assert_eq!(AgentId::ClaudeCode.as_str(), "claude-code");
        assert_eq!(AgentId::CursorCli.as_str(), "cursor-cli");
        assert_eq!(AgentId::GitHubCopilot.as_str(), "github-copilot");
        assert_eq!(AgentId::Goose.as_str(), "goose");
        assert_eq!(AgentId::Unknown.as_str(), "unknown");
    }

    #[test]
    fn catalog_invariants_all_slugs_unique_valid_and_round_trip() {
        let mut seen_slugs = BTreeSet::new();
        let mut seen_aliases = BTreeSet::new();

        for &id in AgentId::all() {
            assert!(id.is_known());
            let slug = id.as_str();
            assert!(!slug.is_empty());
            assert!(
                slug.bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-'),
                "slug {slug} is not url-safe lowercase"
            );
            assert!(seen_slugs.insert(slug), "duplicate slug {slug}");
            assert!(!id.name().is_empty(), "empty display name for {slug}");

            // Round-trip through AGENT env var, Display, AsRef<str>, and FromStr.
            let env = env_from(&[("AGENT", slug)]);
            let agent = detect_with(env, |_| false).unwrap();
            assert_eq!(agent.id, id, "slug {slug} did not round-trip");
            assert_eq!(agent.name, id.name());
            assert_eq!(id.to_string(), slug);
            assert_eq!(id.as_ref(), slug);
            assert_eq!(slug.parse::<AgentId>().unwrap(), id);

            // Every alias is unique across all agents and parses back cleanly.
            assert_eq!(id.aliases().first().copied(), Some(slug));
            for &alias in id.aliases() {
                assert!(seen_aliases.insert(alias), "duplicate alias {alias}");
                assert_eq!(alias.parse::<AgentId>().unwrap(), id);
                assert_eq!(AgentId::from_generic_env(alias), Some(id));
            }
        }

        // Unknown round-trips through Display/FromStr, but is not known.
        assert!(!AgentId::Unknown.is_known());
        assert_eq!("unknown".parse::<AgentId>().unwrap(), AgentId::Unknown);
        assert_eq!(AgentId::from_generic_env("unknown"), None);
        assert!("definitely-not-an-agent".parse::<AgentId>().is_err());
    }

    #[test]
    fn signal_display_formats_env_and_file() {
        let env_sig = Signal::EnvVar {
            name: "CLAUDECODE",
            value: "1".to_string(),
        };
        assert_eq!(env_sig.to_string(), "env CLAUDECODE=1");
        let file_sig = Signal::File {
            path: "/opt/.devin",
        };
        assert_eq!(file_sig.to_string(), "file /opt/.devin");
    }

    #[test]
    fn detector_builder_and_fast_path_agree() {
        let mut map = BTreeMap::new();
        map.insert("CLAUDECODE".to_string(), "1".to_string());
        let detector = Detector::from_env(&map);
        assert!(detector.is_ai_agent());
        assert_eq!(detector.detect().unwrap().id, AgentId::ClaudeCode);

        let empty: &[(&str, &str)] = &[];
        let devin = Detector::from_env(empty).with_file_exists(|p| p == "/opt/.devin");
        assert!(devin.is_ai_agent());
        assert_eq!(devin.detect().unwrap().id, AgentId::Devin);
        assert!(!devin.no_filesystem().is_ai_agent());
    }

    #[test]
    fn detect_all_and_explain_surface_nested_agents_refinements_and_ignored() {
        // Nested agent: outer Cursor + inner Claude Code + Cowork refinement + near-miss.
        let report = Detector::from_env([
            ("AI_AGENT", "cursor"),
            ("CLAUDECODE", "1"),
            ("CLAUDE_CODE_IS_COWORK", "1"),
            ("AGENT", "false"),
            ("CURSOR_TRACE_ID", "trace-only"),
        ])
        .explain();

        assert_eq!(report.primary.as_ref().unwrap().id, AgentId::Cursor);
        let ids: Vec<AgentId> = report.matches.iter().map(|a| a.id).collect();
        assert_eq!(ids, alloc::vec![AgentId::Cursor, AgentId::Cowork]);
        assert!(
            report
                .signals
                .iter()
                .any(|s| s.kind == SignalKind::Refinement && s.agent == AgentId::Cowork)
        );
        assert!(
            report
                .ignored
                .iter()
                .any(|i| i.name == "AGENT" && i.value == "false")
        );
        assert!(report.ignored.iter().any(|i| i.name == "CURSOR_TRACE_ID"));
    }

    #[test]
    fn agent_var_classifies_new_names() {
        for (val, expected) in [
            ("replit", AgentId::Replit),
            ("antigravity", AgentId::Antigravity),
            ("github-copilot", AgentId::GitHubCopilot),
            ("github-copilot-cli", AgentId::GitHubCopilot),
            ("cursor-cli", AgentId::CursorCli),
            ("augment-cli", AgentId::Augment),
            ("crush", AgentId::Crush),
            ("qwen", AgentId::QwenCode),
            ("iflow", AgentId::IflowCli),
            ("amazonq", AgentId::AmazonQCli),
            ("roo", AgentId::RooCode),
            ("cowork", AgentId::Cowork),
            ("codebuddy", AgentId::CodeBuddy),
            ("grok", AgentId::GrokCli),
            ("oz", AgentId::Warp),
            ("kiro-cli", AgentId::Kiro),
            ("firebender", AgentId::Firebender),
            ("openhands", AgentId::OpenHands),
            ("vecli", AgentId::VeCli),
            ("v0", AgentId::V0),
        ] {
            let env = env_from(&[("AGENT", val)]);
            assert_eq!(
                detect_with(env, |_| false).unwrap().id,
                expected,
                "val={val}"
            );
        }
    }

    #[test]
    fn scrub_env_and_impersonate_env_work_in_no_std() {
        let mut env = BTreeMap::new();
        for (k, v) in [
            ("CLAUDECODE", "1"),
            ("CLAUDE_CODE_SESSION_ID", "s-1"),
            ("PATH", "/usr/bin"),
            ("HOME", "/home/alice"),
            ("PAGER", "head -n 10000 | cat"),
            ("PS1", "###PS1JSON###{}"),
            ("AWS_EXECUTION_ENV", "AWS_Lambda_nodejs22.x"),
            ("OR_APP_NAME", "Aider"),
        ] {
            env.insert(k.to_string(), v.to_string());
        }
        let scrubbed = scrub_env(&env);
        assert!(!scrubbed.contains_key("CLAUDECODE"));
        assert!(!scrubbed.contains_key("CLAUDE_CODE_SESSION_ID"));
        assert!(!scrubbed.contains_key("PAGER"));
        assert!(!scrubbed.contains_key("PS1"));
        assert!(!scrubbed.contains_key("OR_APP_NAME"));
        assert_eq!(scrubbed.get("PATH").map(String::as_str), Some("/usr/bin"));
        assert_eq!(
            scrubbed.get("HOME").map(String::as_str),
            Some("/home/alice")
        );
        assert_eq!(
            scrubbed.get("AWS_EXECUTION_ENV").map(String::as_str),
            Some("AWS_Lambda_nodejs22.x")
        );
        assert!(Detector::from_env(&scrubbed).detect().is_none());

        let impersonated = impersonate_env(&env, AgentId::KimiCode);
        assert_eq!(
            Detector::from_env(&impersonated).detect().unwrap().id,
            AgentId::KimiCode
        );
    }
}

#[cfg(all(test, feature = "serde"))]
mod serde_tests {
    use super::*;
    use alloc::string::ToString;
    use serde::Deserialize;
    use serde::de::value::{Error as DeError, StrDeserializer};
    use serde::ser::{self, Serialize, SerializeSeq, SerializeStruct, Serializer};

    #[derive(Debug)]
    struct JsonError(String);

    impl fmt::Display for JsonError {
        fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
            f.write_str(&self.0)
        }
    }

    impl core::error::Error for JsonError {}

    impl ser::Error for JsonError {
        fn custom<T: fmt::Display>(msg: T) -> Self {
            Self(msg.to_string())
        }
    }

    struct MiniJson {
        out: String,
    }

    impl MiniJson {
        fn to_string<T: Serialize + ?Sized>(value: &T) -> String {
            let mut ser = Self { out: String::new() };
            value.serialize(&mut ser).expect("serialization succeeds");
            ser.out
        }

        fn push_str(&mut self, value: &str) {
            self.out.push('"');
            for c in value.chars() {
                match c {
                    '"' => self.out.push_str("\\\""),
                    '\\' => self.out.push_str("\\\\"),
                    c => self.out.push(c),
                }
            }
            self.out.push('"');
        }
    }

    struct SeqSer<'a> {
        ser: &'a mut MiniJson,
        first: bool,
    }

    impl SerializeSeq for SeqSer<'_> {
        type Ok = ();
        type Error = JsonError;

        fn serialize_element<T: Serialize + ?Sized>(&mut self, value: &T) -> Result<(), JsonError> {
            if !self.first {
                self.ser.out.push(',');
            }
            self.first = false;
            value.serialize(&mut *self.ser)
        }

        fn end(self) -> Result<(), JsonError> {
            self.ser.out.push(']');
            Ok(())
        }
    }

    struct StructSer<'a> {
        ser: &'a mut MiniJson,
        first: bool,
    }

    impl SerializeStruct for StructSer<'_> {
        type Ok = ();
        type Error = JsonError;

        fn serialize_field<T: Serialize + ?Sized>(
            &mut self,
            key: &'static str,
            value: &T,
        ) -> Result<(), JsonError> {
            if !self.first {
                self.ser.out.push(',');
            }
            self.first = false;
            self.ser.push_str(key);
            self.ser.out.push(':');
            value.serialize(&mut *self.ser)
        }

        fn end(self) -> Result<(), JsonError> {
            self.ser.out.push('}');
            Ok(())
        }
    }

    impl<'a> Serializer for &'a mut MiniJson {
        type Ok = ();
        type Error = JsonError;
        type SerializeSeq = SeqSer<'a>;
        type SerializeTuple = ser::Impossible<(), JsonError>;
        type SerializeTupleStruct = ser::Impossible<(), JsonError>;
        type SerializeTupleVariant = ser::Impossible<(), JsonError>;
        type SerializeMap = ser::Impossible<(), JsonError>;
        type SerializeStruct = StructSer<'a>;
        type SerializeStructVariant = ser::Impossible<(), JsonError>;

        fn serialize_bool(self, v: bool) -> Result<(), JsonError> {
            self.out.push_str(if v { "true" } else { "false" });
            Ok(())
        }
        fn serialize_i8(self, _v: i8) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_i16(self, _v: i16) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_i32(self, _v: i32) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_i64(self, _v: i64) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_u8(self, _v: u8) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_u16(self, _v: u16) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_u32(self, _v: u32) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_u64(self, _v: u64) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_f32(self, _v: f32) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_f64(self, _v: f64) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_char(self, _v: char) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_str(self, v: &str) -> Result<(), JsonError> {
            self.push_str(v);
            Ok(())
        }
        fn serialize_bytes(self, _v: &[u8]) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_none(self) -> Result<(), JsonError> {
            self.out.push_str("null");
            Ok(())
        }
        fn serialize_some<T: Serialize + ?Sized>(self, value: &T) -> Result<(), JsonError> {
            value.serialize(self)
        }
        fn serialize_unit(self) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_unit_struct(self, _name: &'static str) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_unit_variant(
            self,
            _n: &'static str,
            _i: u32,
            _v: &'static str,
        ) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_newtype_struct<T: Serialize + ?Sized>(
            self,
            _n: &'static str,
            _v: &T,
        ) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_newtype_variant<T: Serialize + ?Sized>(
            self,
            _n: &'static str,
            _i: u32,
            _v: &'static str,
            _val: &T,
        ) -> Result<(), JsonError> {
            unimplemented!()
        }
        fn serialize_seq(self, _len: Option<usize>) -> Result<Self::SerializeSeq, JsonError> {
            self.out.push('[');
            Ok(SeqSer {
                ser: self,
                first: true,
            })
        }
        fn serialize_tuple(self, _len: usize) -> Result<Self::SerializeTuple, JsonError> {
            unimplemented!()
        }
        fn serialize_tuple_struct(
            self,
            _n: &'static str,
            _l: usize,
        ) -> Result<Self::SerializeTupleStruct, JsonError> {
            unimplemented!()
        }
        fn serialize_tuple_variant(
            self,
            _n: &'static str,
            _i: u32,
            _v: &'static str,
            _l: usize,
        ) -> Result<Self::SerializeTupleVariant, JsonError> {
            unimplemented!()
        }
        fn serialize_map(self, _len: Option<usize>) -> Result<Self::SerializeMap, JsonError> {
            unimplemented!()
        }
        fn serialize_struct(
            self,
            _name: &'static str,
            _len: usize,
        ) -> Result<Self::SerializeStruct, JsonError> {
            self.out.push('{');
            Ok(StructSer {
                ser: self,
                first: true,
            })
        }
        fn serialize_struct_variant(
            self,
            _n: &'static str,
            _i: u32,
            _v: &'static str,
            _l: usize,
        ) -> Result<Self::SerializeStructVariant, JsonError> {
            unimplemented!()
        }
    }

    fn de_str<'de, T: Deserialize<'de>>(input: &'de str) -> Result<T, DeError> {
        T::deserialize(StrDeserializer::<DeError>::new(input))
    }

    #[test]
    fn agent_id_round_trips_all_variants_and_aliases() {
        for &id in AgentId::all() {
            let serialized = MiniJson::to_string(&id);
            assert_eq!(serialized, format!("\"{}\"", id.as_str()));
            let parsed: AgentId = de_str(id.as_str()).expect("canonical slug deserializes");
            assert_eq!(parsed, id);
        }

        assert_eq!(MiniJson::to_string(&AgentId::Unknown), "\"unknown\"");
        assert_eq!(de_str::<AgentId>("unknown").unwrap(), AgentId::Unknown);
        assert_eq!(de_str::<AgentId>("claude").unwrap(), AgentId::ClaudeCode);
        assert!(de_str::<AgentId>("definitely-not-an-agent").is_err());
    }

    #[test]
    fn signal_kind_round_trips_all_variants() {
        let cases = [
            (SignalKind::Generic, "generic"),
            (SignalKind::Refinement, "refinement"),
            (SignalKind::ToolEnv, "tool_env"),
            (SignalKind::File, "file"),
            (SignalKind::GenericFallback, "generic_fallback"),
        ];
        for (kind, expected) in cases {
            assert_eq!(MiniJson::to_string(&kind), format!("\"{expected}\""));
            assert_eq!(de_str::<SignalKind>(expected).unwrap(), kind);
        }
        assert!(de_str::<SignalKind>("bogus").is_err());
    }

    #[test]
    fn signal_and_agent_and_report_serialize_with_stable_schema() {
        let env_sig = Signal::EnvVar {
            name: "CLAUDECODE",
            value: "1".to_string(),
        };
        assert_eq!(
            MiniJson::to_string(&env_sig),
            r#"{"type":"env","name":"CLAUDECODE","value":"1"}"#
        );

        let file_sig = Signal::File {
            path: "/opt/.devin",
        };
        assert_eq!(
            MiniJson::to_string(&file_sig),
            r#"{"type":"file","path":"/opt/.devin"}"#
        );

        let report = Detector::from_env([
            ("CLAUDECODE", "1"),
            ("CLAUDE_CODE_SESSION_ID", "sess-42"),
            ("AGENT", "false"),
        ])
        .explain();

        let agent_json = MiniJson::to_string(report.primary.as_ref().unwrap());
        assert_eq!(
            agent_json,
            r#"{"id":"claude-code","name":"Claude Code","signal":{"type":"env","name":"CLAUDECODE","value":"1"},"session_id":"sess-42","traceparent":null}"#
        );

        let report_json = MiniJson::to_string(&report);
        assert!(report_json.contains(r#""primary":{"id":"claude-code""#));
        assert!(report_json.contains(r#""kind":"tool_env""#));
        assert!(report_json.contains(r#""ignored":[{"name":"AGENT","value":"false""#));
    }
}
