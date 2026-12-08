//! `is-ai-agent` command-line tool.
//!
//! Exits `0` when an AI agent is detected, `1` when none is, and `2` on a
//! usage error, so it composes directly with shell conditionals:
//!
//! ```sh
//! if is-ai-agent; then echo "running under an agent"; fi
//! ```
//!
//! Silent by default. `--output <FORMAT>` prints details to stdout without
//! changing the exit status.

use std::collections::BTreeMap;
use std::ffi::OsString;
use std::io::{self, Read, Write};
use std::process::ExitCode;

use is_ai_agent::{
    Agent, AgentId, DetectionReport, Detector, IgnoredSignal, MatchedSignal, Signal, SignalKind,
};

const DETECTED: u8 = 0;
const NOT_DETECTED: u8 = 1;
const USAGE_ERROR: u8 = 2;

const HELP: &str = "\
Detect whether this process is being run by an AI coding agent.

Usage: is-ai-agent [OPTIONS]

Exit status:
  0  an AI agent was detected (or matched `--is` / `--known` filters)
  1  no matching AI agent was detected
  2  usage error

Options:
  -o, --output [<FORMAT>]  Print details to stdout (exit status is unchanged):
                             id          agent slug, e.g. `claude-code` (default; nothing if none)
                             name        display name, e.g. `Claude Code` (nothing if none)
                             text        one-line human-readable summary
                             json        full detection result as a JSON object
                             session-id  session/thread/run correlation ID (nothing if unavailable)
                             trace-id    W3C 32-hex trace ID (nothing if unavailable)
                             signal      matched signal, e.g. `env CLAUDECODE=1`
  -q, --quiet              Suppress stdout output (default; exit status only)
      --explain            Show primary agent, all matched signals, nested agents, and ignored vars
      --all                Include all detected agents in priority order (surfaces nested agents)
      --is <AGENT>         Exit 0 only if the detected agent matches <AGENT> (repeatable)
      --known              Ignore generic unknown fallbacks (`AGENT=1`, unrecognized `AI_AGENT`)
      --list               List all supported agent slugs (or JSON catalog with `-o json`)
      --from-env0          Read NUL-delimited `KEY=VALUE\\0` env from stdin (e.g. `/proc/$PID/environ`)
      --no-fs              Skip filesystem marker checks (e.g. `/opt/.devin`)
  -h, --help               Print help
  -V, --version            Print version

Examples:
  if is-ai-agent; then echo \"agent\"; fi
  if is-ai-agent --is claude-code --is cowork; then echo \"claude\"; fi
  agent=$(is-ai-agent --output) && echo \"running under $agent\"
  is-ai-agent -o json | jq .
  is-ai-agent --explain
  is-ai-agent --from-env0 -o json < /proc/$$/environ
";

#[derive(Clone, Copy, PartialEq, Eq)]
enum Format {
    Id,
    Name,
    Text,
    Json,
    SessionId,
    TraceId,
    Signal,
}

impl Format {
    fn parse(value: &str) -> Option<Self> {
        match value {
            "id" => Some(Self::Id),
            "name" => Some(Self::Name),
            "text" => Some(Self::Text),
            "json" => Some(Self::Json),
            "session-id" => Some(Self::SessionId),
            "trace-id" => Some(Self::TraceId),
            "signal" => Some(Self::Signal),
            _ => None,
        }
    }
}

struct Options {
    format: Option<Format>,
    explain: bool,
    all: bool,
    known_only: bool,
    list: bool,
    from_env0: bool,
    no_fs: bool,
    match_agents: Vec<AgentId>,
}

enum Command {
    Run(Options),
    Help,
    Version,
}

fn parse_args(args: impl IntoIterator<Item = OsString>) -> Result<Command, String> {
    let mut utf8_args = Vec::new();
    for arg in args {
        let arg = arg
            .into_string()
            .map_err(|bad| format!("non-UTF-8 argument '{}'", bad.to_string_lossy()))?;
        utf8_args.push(arg);
    }

    let mut opts = Options {
        format: None,
        explain: false,
        all: false,
        known_only: false,
        list: false,
        from_env0: false,
        no_fs: false,
        match_agents: Vec::new(),
    };

    let mut args = utf8_args.into_iter().peekable();
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "-h" | "--help" => return Ok(Command::Help),
            "-V" | "--version" => return Ok(Command::Version),
            "-q" | "--quiet" => opts.format = None,
            "--explain" => opts.explain = true,
            "--all" => opts.all = true,
            "--known" => opts.known_only = true,
            "--list" => opts.list = true,
            "--from-env0" => opts.from_env0 = true,
            "--no-fs" => opts.no_fs = true,
            "--is" => {
                let raw = args
                    .next()
                    .ok_or_else(|| "missing agent identifier for '--is'".to_string())?;
                let id = parse_agent_filter(&raw)?;
                opts.match_agents.push(id);
            }
            // A bare `-o`/`--output` defaults to `id`; the following argument
            // is only taken as the format when it isn't another flag.
            "-o" | "--output" => {
                let value = args
                    .next_if(|next| !next.starts_with('-'))
                    .unwrap_or_else(|| "id".to_string());
                opts.format = Some(parse_format(&value)?);
            }
            _ => {
                if let Some(v) = arg.strip_prefix("--output=") {
                    opts.format = Some(parse_format(v)?);
                } else if let Some(v) = arg.strip_prefix("--is=") {
                    opts.match_agents.push(parse_agent_filter(v)?);
                } else if let Some(v) = arg.strip_prefix("-o").filter(|v| !v.is_empty()) {
                    let v = v.strip_prefix('=').unwrap_or(v);
                    opts.format = Some(parse_format(v)?);
                } else {
                    return Err(format!("unexpected argument '{arg}'"));
                }
            }
        }
    }
    Ok(Command::Run(opts))
}

fn parse_format(value: &str) -> Result<Format, String> {
    Format::parse(value).ok_or_else(|| {
        format!(
            "invalid output format '{value}' (expected id, name, text, json, session-id, trace-id or signal)"
        )
    })
}

fn parse_agent_filter(value: &str) -> Result<AgentId, String> {
    value
        .parse::<AgentId>()
        .map_err(|err| format!("{err} (run '--list' to see supported slugs)"))
}

fn read_env0_stdin() -> Result<BTreeMap<String, String>, String> {
    let mut bytes = Vec::new();
    io::stdin()
        .read_to_end(&mut bytes)
        .map_err(|err| format!("failed to read stdin: {err}"))?;
    let mut map = BTreeMap::new();
    for entry in bytes.split(|&b| b == 0) {
        if entry.is_empty() {
            continue;
        }
        let text = String::from_utf8_lossy(entry);
        if let Some((k, v)) = text.split_once('=') {
            map.insert(k.to_string(), v.to_string());
        }
    }
    Ok(map)
}

fn main() -> ExitCode {
    let command = match parse_args(std::env::args_os().skip(1)) {
        Ok(command) => command,
        Err(message) => {
            eprintln!("is-ai-agent: {message}\n\nFor more information, try '--help'.");
            return ExitCode::from(USAGE_ERROR);
        }
    };

    let opts = match command {
        Command::Help => return emit(HELP.to_string(), DETECTED),
        Command::Version => {
            return emit(
                format!("is-ai-agent {}\n", env!("CARGO_PKG_VERSION")),
                DETECTED,
            );
        }
        Command::Run(opts) => opts,
    };

    if opts.list {
        return emit(render_list(opts.format), DETECTED);
    }

    let report = if opts.from_env0 {
        let env_map = match read_env0_stdin() {
            Ok(map) => map,
            Err(message) => {
                eprintln!("is-ai-agent: {message}");
                return ExitCode::from(USAGE_ERROR);
            }
        };
        Detector::from_env(env_map).explain()
    } else if opts.no_fs {
        Detector::process().no_filesystem().explain()
    } else {
        Detector::process().explain()
    };

    let filtered_matches: Vec<&Agent> = report
        .matches
        .iter()
        .filter(|a| !opts.known_only || a.is_known())
        .filter(|a| opts.match_agents.is_empty() || opts.match_agents.contains(&a.id))
        .collect();

    let primary = report
        .primary
        .as_ref()
        .filter(|a| !opts.known_only || a.is_known())
        .filter(|a| opts.match_agents.is_empty() || opts.match_agents.contains(&a.id));

    let detected = if opts.all {
        !filtered_matches.is_empty()
    } else {
        primary.is_some()
    };
    let status = if detected { DETECTED } else { NOT_DETECTED };

    if opts.explain {
        let output = match opts.format {
            Some(Format::Json) => format!("{}\n", explain_to_json(&report)),
            _ => render_explain_text(&report),
        };
        return emit(output, status);
    }

    match opts.format {
        None => ExitCode::from(status),
        Some(format) if opts.all => emit(render_all(format, &filtered_matches), status),
        Some(format) => emit(render_one(format, primary), status),
    }
}

/// Write `output` to stdout, ignoring errors such as a closed pipe so that a
/// consumer like `head` can never turn detection into a panic.
fn emit(output: String, status: u8) -> ExitCode {
    let mut stdout = io::stdout().lock();
    let _ = stdout.write_all(output.as_bytes());
    let _ = stdout.flush();
    ExitCode::from(status)
}

fn render_list(format: Option<Format>) -> String {
    if format == Some(Format::Json) {
        let items: Vec<String> = AgentId::all()
            .iter()
            .map(|id| {
                let aliases: Vec<String> = id.aliases().iter().map(|a| json_str(a)).collect();
                format!(
                    r#"{{"id":{},"name":{},"aliases":[{}],"has_session_id":{}}}"#,
                    json_str(id.as_str()),
                    json_str(id.name()),
                    aliases.join(","),
                    id.has_session_id_support()
                )
            })
            .collect();
        return format!("[{}]\n", items.join(","));
    }
    let mut out = String::new();
    for id in AgentId::all() {
        out.push_str(id.as_str());
        out.push('\n');
    }
    out
}

fn render_one(format: Format, agent: Option<&Agent>) -> String {
    match (format, agent) {
        (Format::Id, Some(agent)) => format!("{}\n", agent.id.as_str()),
        (Format::Name, Some(agent)) => format!("{}\n", agent.name),
        (Format::SessionId, Some(agent)) => agent
            .session_id
            .as_deref()
            .map_or_else(String::new, |s| format!("{}\n", sanitize_text(s))),
        (Format::TraceId, Some(agent)) => agent
            .trace_id()
            .map_or_else(String::new, |t| format!("{t}\n")),
        (Format::Signal, Some(agent)) => format!("{}\n", describe_signal(&agent.signal)),
        (
            Format::Id | Format::Name | Format::SessionId | Format::TraceId | Format::Signal,
            None,
        ) => String::new(),
        (Format::Text, Some(agent)) => format!(
            "{} ({}) detected via {}\n",
            agent.name,
            agent.id.as_str(),
            describe_signal(&agent.signal)
        ),
        (Format::Text, None) => "no AI agent detected\n".to_string(),
        (Format::Json, agent) => format!("{}\n", to_json(agent)),
    }
}

fn render_all(format: Format, agents: &[&Agent]) -> String {
    if format == Format::Json {
        let items: Vec<String> = agents.iter().map(|a| to_json(Some(a))).collect();
        return format!("[{}]\n", items.join(","));
    }
    if agents.is_empty() {
        return render_one(format, None);
    }
    let mut out = String::new();
    for agent in agents {
        out.push_str(&render_one(format, Some(agent)));
    }
    out
}

fn render_explain_text(report: &DetectionReport) -> String {
    let mut out = String::new();
    match &report.primary {
        Some(agent) => {
            out.push_str(&format!(
                "primary: {} ({}) via {}\n",
                agent.name,
                agent.id.as_str(),
                describe_signal(&agent.signal)
            ));
            if let Some(session) = &agent.session_id {
                out.push_str(&format!("session_id: {}\n", sanitize_text(session)));
            }
            if let Some(trace_id) = agent.trace_id() {
                let sampled = agent.trace_sampled().unwrap_or(false);
                out.push_str(&format!("trace_id: {trace_id} (sampled={sampled})\n"));
            }
        }
        None => out.push_str("primary: none\n"),
    }
    if report.matches.len() > 1 {
        out.push_str("all_matches:\n");
        for agent in &report.matches {
            out.push_str(&format!(
                "  - {} ({}) via {}\n",
                agent.name,
                agent.id.as_str(),
                describe_signal(&agent.signal)
            ));
        }
    }
    if !report.signals.is_empty() {
        out.push_str("signals:\n");
        for sig in &report.signals {
            out.push_str(&format!(
                "  - [{}] {} via {}\n",
                signal_kind_str(sig.kind),
                sig.agent.as_str(),
                describe_signal(&sig.signal)
            ));
        }
    }
    if !report.ignored.is_empty() {
        out.push_str("ignored:\n");
        for ig in &report.ignored {
            out.push_str(&format!(
                "  - {}={} ({})\n",
                ig.name,
                sanitize_text(&ig.value),
                ig.reason
            ));
        }
    }
    out
}

fn signal_kind_str(kind: SignalKind) -> &'static str {
    match kind {
        SignalKind::Generic => "generic",
        SignalKind::Refinement => "refinement",
        SignalKind::ToolEnv => "tool_env",
        SignalKind::File => "file",
        SignalKind::GenericFallback => "generic_fallback",
        _ => "unknown",
    }
}

fn describe_signal(signal: &Signal) -> String {
    match signal {
        Signal::EnvVar { name, value } => format!("env {name}={}", sanitize_text(value)),
        Signal::File { path } => format!("file {path}"),
        _ => "unknown signal".to_string(),
    }
}

/// Escape control characters (newlines, tabs, ANSI escapes, etc.) so `-o text`
/// always stays a single safe line while leaving ordinary printable values untouched.
fn sanitize_text(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for c in value.chars() {
        match c {
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c.is_control() => out.extend(c.escape_default()),
            c => out.push(c),
        }
    }
    out
}

fn signal_to_json(signal: &Signal) -> String {
    match signal {
        Signal::EnvVar { name, value } => format!(
            r#"{{"type":"env","name":{},"value":{}}}"#,
            json_str(name),
            json_str(value)
        ),
        Signal::File { path } => format!(r#"{{"type":"file","path":{}}}"#, json_str(path)),
        _ => r#"{"type":"unknown"}"#.to_string(),
    }
}

/// A stable schema: every key is always present, `null` when unavailable.
fn to_json(agent: Option<&Agent>) -> String {
    let Some(agent) = agent else {
        return r#"{"detected":false,"id":null,"name":null,"signal":null,"session_id":null,"trace_id":null,"traceparent":null}"#.to_string();
    };
    format!(
        r#"{{"detected":true,"id":{},"name":{},"signal":{},"session_id":{},"trace_id":{},"traceparent":{}}}"#,
        json_str(agent.id.as_str()),
        json_str(agent.name),
        signal_to_json(&agent.signal),
        json_opt(agent.session_id.as_deref()),
        json_opt(agent.trace_id()),
        json_opt(agent.traceparent.as_deref()),
    )
}

fn matched_signal_to_json(sig: &MatchedSignal) -> String {
    format!(
        r#"{{"agent":{},"kind":{},"signal":{}}}"#,
        json_str(sig.agent.as_str()),
        json_str(signal_kind_str(sig.kind)),
        signal_to_json(&sig.signal),
    )
}

fn ignored_signal_to_json(ig: &IgnoredSignal) -> String {
    format!(
        r#"{{"name":{},"value":{},"reason":{}}}"#,
        json_str(ig.name),
        json_str(&ig.value),
        json_str(ig.reason),
    )
}

fn explain_to_json(report: &DetectionReport) -> String {
    let matches: Vec<String> = report.matches.iter().map(|a| to_json(Some(a))).collect();
    let signals: Vec<String> = report.signals.iter().map(matched_signal_to_json).collect();
    let ignored: Vec<String> = report.ignored.iter().map(ignored_signal_to_json).collect();
    format!(
        r#"{{"primary":{},"matches":[{}],"signals":[{}],"ignored":[{}]}}"#,
        to_json(report.primary.as_ref()),
        matches.join(","),
        signals.join(","),
        ignored.join(","),
    )
}

fn json_opt(value: Option<&str>) -> String {
    value.map_or_else(|| "null".to_string(), json_str)
}

fn json_str(value: &str) -> String {
    let mut out = String::with_capacity(value.len() + 2);
    out.push('"');
    for c in value.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
