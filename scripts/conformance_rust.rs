//! Zero-dependency Rust conformance driver for `spec/conformance.json`.
//!
//! Compiled on demand against `src/lib.rs` into a temporary directory so it
//! never adds dependencies or files to the published Rust crate.
//!
//! Protocol:
//!   stdin:  {"list_agents": true, "cases": [...]}
//!   stdout: {"agents": [...], "results": [...]}

use std::collections::{BTreeMap, BTreeSet};
use std::io::{self, Read, Write};
use std::str::FromStr;

use is_ai_agent::{
    Agent, AgentId, DetectionReport, Detector, IgnoredSignal, MatchedSignal, Signal, SignalKind,
    impersonate_env, scrub_env,
};

#[derive(Debug, Clone)]
enum Json {
    Null,
    Bool(bool),
    Number,
    Str(String),
    Array(Vec<Json>),
    Object(BTreeMap<String, Json>),
}

impl Json {
    fn as_obj(&self) -> &BTreeMap<String, Json> {
        match self {
            Json::Object(map) => map,
            other => panic!("expected JSON object, got {other:?}"),
        }
    }

    fn as_arr(&self) -> &[Json] {
        match self {
            Json::Array(arr) => arr,
            other => panic!("expected JSON array, got {other:?}"),
        }
    }

    fn as_str(&self) -> &str {
        match self {
            Json::Str(s) => s,
            other => panic!("expected JSON string, got {other:?}"),
        }
    }

    fn as_bool(&self) -> bool {
        match self {
            Json::Bool(b) => *b,
            other => panic!("expected JSON bool, got {other:?}"),
        }
    }
}

struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> Parser<'a> {
    fn new(input: &'a str) -> Self {
        Self {
            bytes: input.as_bytes(),
            pos: 0,
        }
    }

    fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn expect(&mut self, byte: u8) {
        self.skip_ws();
        assert_eq!(
            self.peek(),
            Some(byte),
            "expected {:?} at pos {}",
            byte as char,
            self.pos
        );
        self.pos += 1;
    }

    fn parse_value(&mut self) -> Json {
        self.skip_ws();
        match self.peek().expect("unexpected EOF") {
            b'{' => self.parse_object(),
            b'[' => self.parse_array(),
            b'"' => Json::Str(self.parse_string()),
            b't' => {
                self.consume_lit(b"true");
                Json::Bool(true)
            }
            b'f' => {
                self.consume_lit(b"false");
                Json::Bool(false)
            }
            b'n' => {
                self.consume_lit(b"null");
                Json::Null
            }
            b'-' | b'0'..=b'9' => self.parse_number(),
            other => panic!("unexpected byte {:?} at pos {}", other as char, self.pos),
        }
    }

    fn consume_lit(&mut self, lit: &[u8]) {
        assert!(
            self.bytes[self.pos..].starts_with(lit),
            "expected literal at pos {}",
            self.pos
        );
        self.pos += lit.len();
    }

    fn parse_number(&mut self) -> Json {
        if self.peek() == Some(b'-') {
            self.pos += 1;
        }
        while let Some(b) = self.peek() {
            if b.is_ascii_digit() || matches!(b, b'.' | b'e' | b'E' | b'+' | b'-') {
                self.pos += 1;
            } else {
                break;
            }
        }
        Json::Number
    }

    fn parse_hex4(&mut self) -> u16 {
        let slice = &self.bytes[self.pos..self.pos + 4];
        self.pos += 4;
        let hex = std::str::from_utf8(slice).unwrap();
        u16::from_str_radix(hex, 16).unwrap()
    }

    fn parse_string(&mut self) -> String {
        self.expect(b'"');
        let mut out = String::new();
        while self.pos < self.bytes.len() {
            let b = self.bytes[self.pos];
            self.pos += 1;
            if b == b'"' {
                return out;
            }
            if b == b'\\' {
                let esc = self.bytes[self.pos];
                self.pos += 1;
                match esc {
                    b'"' => out.push('"'),
                    b'\\' => out.push('\\'),
                    b'/' => out.push('/'),
                    b'b' => out.push('\u{0008}'),
                    b'f' => out.push('\u{000c}'),
                    b'n' => out.push('\n'),
                    b'r' => out.push('\r'),
                    b't' => out.push('\t'),
                    b'u' => {
                        let code = self.parse_hex4();
                        if (0xD800..=0xDBFF).contains(&code) {
                            assert_eq!(&self.bytes[self.pos..self.pos + 2], b"\\u");
                            self.pos += 2;
                            let low = self.parse_hex4();
                            let cp = 0x10000
                                + (((code as u32 - 0xD800) << 10) | (low as u32 - 0xDC00));
                            out.push(char::from_u32(cp).unwrap());
                        } else {
                            out.push(char::from_u32(code as u32).unwrap());
                        }
                    }
                    other => panic!("invalid JSON escape \\{}", other as char),
                }
            } else if b < 0x80 {
                out.push(b as char);
            } else {
                let start = self.pos - 1;
                let rest = std::str::from_utf8(&self.bytes[start..]).unwrap();
                let ch = rest.chars().next().unwrap();
                out.push(ch);
                self.pos = start + ch.len_utf8();
            }
        }
        panic!("unterminated JSON string");
    }

    fn parse_array(&mut self) -> Json {
        self.expect(b'[');
        let mut items = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b']') {
            self.pos += 1;
            return Json::Array(items);
        }
        loop {
            items.push(self.parse_value());
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b']') => {
                    self.pos += 1;
                    return Json::Array(items);
                }
                other => panic!("expected ',' or ']' in array, got {other:?}"),
            }
        }
    }

    fn parse_object(&mut self) -> Json {
        self.expect(b'{');
        let mut map = BTreeMap::new();
        self.skip_ws();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            return Json::Object(map);
        }
        loop {
            self.skip_ws();
            let key = self.parse_string();
            self.expect(b':');
            let val = self.parse_value();
            map.insert(key, val);
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b'}') => {
                    self.pos += 1;
                    return Json::Object(map);
                }
                other => panic!("expected ',' or '}}' in object, got {other:?}"),
            }
        }
    }
}

fn json_str(value: &str) -> String {
    let mut out = String::with_capacity(value.len() + 2);
    out.push('"');
    for c in value.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\u{0008}' => out.push_str("\\b"),
            '\u{000c}' => out.push_str("\\f"),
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

fn json_opt_str(value: Option<&str>) -> String {
    value.map_or_else(|| "null".to_owned(), json_str)
}

fn json_opt_bool(value: Option<bool>) -> &'static str {
    match value {
        Some(true) => "true",
        Some(false) => "false",
        None => "null",
    }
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

fn signal_to_json(signal: &Signal) -> String {
    match signal {
        Signal::EnvVar { name, value } => format!(
            r#"{{"type":"env","name":{},"value":{}}}"#,
            json_str(name),
            json_str(value)
        ),
        Signal::File { path } => format!(r#"{{"type":"file","path":{}}}"#, json_str(path)),
        _ => r#"{"type":"unknown"}"#.to_owned(),
    }
}

fn agent_to_json(agent: &Agent) -> String {
    let scoped = agent.scoped_session_id();
    format!(
        r#"{{"id":{},"name":{},"is_known":{},"signal":{},"session_id":{},"scoped_session_id":{},"traceparent":{},"trace_id":{},"parent_id":{},"trace_sampled":{}}}"#,
        json_str(agent.id.as_str()),
        json_str(agent.name),
        agent.is_known(),
        signal_to_json(&agent.signal),
        json_opt_str(agent.session_id.as_deref()),
        json_opt_str(scoped.as_deref()),
        json_opt_str(agent.traceparent.as_deref()),
        json_opt_str(agent.trace_id()),
        json_opt_str(agent.parent_id()),
        json_opt_bool(agent.trace_sampled()),
    )
}

fn opt_agent_to_json(agent: Option<&Agent>) -> String {
    agent.map_or_else(|| "null".to_owned(), agent_to_json)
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

fn report_to_json(report: &DetectionReport) -> String {
    let matches: Vec<String> = report.matches.iter().map(agent_to_json).collect();
    let signals: Vec<String> = report.signals.iter().map(matched_signal_to_json).collect();
    let ignored: Vec<String> = report.ignored.iter().map(ignored_signal_to_json).collect();
    format!(
        r#"{{"primary":{},"matches":[{}],"signals":[{}],"ignored":[{}]}}"#,
        opt_agent_to_json(report.primary.as_ref()),
        matches.join(","),
        signals.join(","),
        ignored.join(","),
    )
}

fn env_map_from_json(value: &Json) -> BTreeMap<String, String> {
    let mut map = BTreeMap::new();
    for (k, v) in value.as_obj() {
        map.insert(k.clone(), v.as_str().to_owned());
    }
    map
}

fn env_map_to_json(map: &BTreeMap<String, String>) -> String {
    let entries: Vec<String> = map
        .iter()
        .map(|(k, v)| format!("{}:{}", json_str(k), json_str(v)))
        .collect();
    format!("{{{}}}", entries.join(","))
}

fn run_case(case: &BTreeMap<String, Json>) -> String {
    let id = case.get("id").expect("case.id").as_str();
    let kind = case.get("kind").expect("case.kind").as_str();
    match kind {
        "explain" => {
            let env = env_map_from_json(case.get("env").expect("case.env"));
            let files: BTreeSet<String> = case
                .get("files")
                .map(|v| v.as_arr().iter().map(|s| s.as_str().to_owned()).collect())
                .unwrap_or_default();
            let detector = Detector::from_env(&env).with_file_exists(|p| files.contains(p));
            let is_agent = detector.is_ai_agent();
            let detected = detector.detect();
            let all: Vec<String> = detector.detect_all().iter().map(agent_to_json).collect();
            let report = detector.explain();
            format!(
                r#"{{"id":{},"is_ai_agent":{},"detect":{},"detect_all":[{}],"explain":{}}}"#,
                json_str(id),
                is_agent,
                opt_agent_to_json(detected.as_ref()),
                all.join(","),
                report_to_json(&report),
            )
        }
        "parse_agent_id" => {
            let input = case.get("input").expect("case.input").as_str();
            match AgentId::from_str(input) {
                Ok(agent_id) => format!(
                    r#"{{"id":{},"ok":true,"agent_id":{}}}"#,
                    json_str(id),
                    json_str(agent_id.as_str()),
                ),
                Err(_) => format!(r#"{{"id":{},"ok":false,"agent_id":null}}"#, json_str(id)),
            }
        }
        "from_generic_env" => {
            let input = case.get("input").expect("case.input").as_str();
            let agent_id = AgentId::from_generic_env(input).map(|a| a.as_str());
            format!(
                r#"{{"id":{},"agent_id":{}}}"#,
                json_str(id),
                json_opt_str(agent_id),
            )
        }
        "scrub_env" => {
            let env = env_map_from_json(case.get("env").expect("case.env"));
            let out = match case.get("impersonate") {
                Some(Json::Str(slug)) => {
                    let target = AgentId::from_str(slug).expect("valid impersonate slug");
                    impersonate_env(&env, target)
                }
                Some(Json::Null) | None => scrub_env(&env),
                other => panic!("unexpected impersonate value: {other:?}"),
            };
            format!(
                r#"{{"id":{},"env":{}}}"#,
                json_str(id),
                env_map_to_json(&out),
            )
        }
        other => panic!("unknown conformance case kind: {other}"),
    }
}

fn render_agents() -> String {
    let items: Vec<String> = AgentId::all()
        .iter()
        .map(|id| {
            let aliases: Vec<String> = id.aliases().iter().map(|a| json_str(a)).collect();
            format!(
                r#"{{"id":{},"name":{},"aliases":[{}],"has_session_id":{}}}"#,
                json_str(id.as_str()),
                json_str(id.name()),
                aliases.join(","),
                id.has_session_id_support(),
            )
        })
        .collect();
    format!("[{}]", items.join(","))
}

fn main() {
    let mut input = String::new();
    io::stdin()
        .read_to_string(&mut input)
        .expect("failed to read stdin");
    let mut parser = Parser::new(&input);
    let root = parser.parse_value();
    let obj = root.as_obj();

    let list_agents = obj
        .get("list_agents")
        .map(|v| v.as_bool())
        .unwrap_or(false);
    let cases = obj
        .get("cases")
        .map(|v| v.as_arr())
        .unwrap_or(&[]);

    let agents_json = if list_agents {
        render_agents()
    } else {
        "[]".to_owned()
    };
    let results: Vec<String> = cases.iter().map(|c| run_case(c.as_obj())).collect();

    let output = format!(
        r#"{{"agents":{},"results":[{}]}}"#,
        agents_json,
        results.join(","),
    );
    let mut stdout = io::stdout().lock();
    stdout.write_all(output.as_bytes()).unwrap();
    stdout.write_all(b"\n").unwrap();
    stdout.flush().unwrap();
}
