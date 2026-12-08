//! End-to-end tests for the `is-ai-agent` binary.
//!
//! Each test runs the binary with a cleared environment so results do not
//! depend on the harness running `cargo test`.

use std::io::Write;
use std::process::{Command, Output, Stdio};

use is_ai_agent::{AgentId, impersonate_command, scrub_command};

fn run(env: &[(&str, &str)], args: &[&str]) -> Output {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_is-ai-agent"));
    cmd.env_clear().args(args);
    // Windows needs SYSTEMROOT to start processes.
    if let Ok(root) = std::env::var("SYSTEMROOT") {
        cmd.env("SYSTEMROOT", root);
    }
    cmd.envs(env.iter().copied());
    cmd.output().expect("failed to run is-ai-agent")
}

fn run_with_stdin(env: &[(&str, &str)], args: &[&str], stdin_bytes: &[u8]) -> Output {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_is-ai-agent"));
    cmd.env_clear()
        .args(args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    if let Ok(root) = std::env::var("SYSTEMROOT") {
        cmd.env("SYSTEMROOT", root);
    }
    cmd.envs(env.iter().copied());
    let mut child = cmd.spawn().expect("failed to spawn is-ai-agent");
    child
        .stdin
        .take()
        .unwrap()
        .write_all(stdin_bytes)
        .expect("failed to write stdin");
    child.wait_with_output().expect("failed to wait")
}

fn stdout(out: &Output) -> &str {
    std::str::from_utf8(&out.stdout).unwrap()
}

// `/opt/.devin` would make the "no agent" cases detect Devin.
fn devin_marker_present() -> bool {
    std::path::Path::new("/opt/.devin").exists()
}

#[test]
fn silent_and_exit_0_when_agent_detected() {
    let out = run(&[("CLAUDECODE", "1")], &[]);
    assert_eq!(out.status.code(), Some(0));
    assert!(out.stdout.is_empty());
    assert!(out.stderr.is_empty());
}

#[test]
fn silent_and_exit_1_when_no_agent() {
    if devin_marker_present() {
        return;
    }
    let out = run(&[], &[]);
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
    assert!(out.stderr.is_empty());
}

#[test]
fn output_id_and_name() {
    let out = run(&[("CLAUDECODE", "1")], &["--output", "id"]);
    assert_eq!(stdout(&out), "claude-code\n");
    let out = run(&[("CLAUDECODE", "1")], &["-o", "name"]);
    assert_eq!(stdout(&out), "Claude Code\n");
    let out = run(&[("CLAUDECODE", "1")], &["--output=id"]);
    assert_eq!(stdout(&out), "claude-code\n");
    let out = run(&[("CLAUDECODE", "1")], &["-oid"]);
    assert_eq!(stdout(&out), "claude-code\n");
}

#[test]
fn output_id_is_empty_and_exit_1_when_no_agent() {
    if devin_marker_present() {
        return;
    }
    let out = run(&[], &["-o", "id"]);
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
}

#[test]
fn output_text() {
    let out = run(&[("CLAUDECODE", "1")], &["-o", "text"]);
    assert_eq!(
        stdout(&out),
        "Claude Code (claude-code) detected via env CLAUDECODE=1\n"
    );
    // Control characters (newlines, ANSI escapes) are escaped so `-o text`
    // remains a single safe line.
    let out = run(&[("AI_AGENT", "weird\nline\x1b[31mred")], &["-o", "text"]);
    assert_eq!(
        stdout(&out),
        "AI agent (unknown) detected via env AI_AGENT=weird\\nline\\u{1b}[31mred\n"
    );
    if !devin_marker_present() {
        let out = run(&[], &["-o", "text"]);
        assert_eq!(stdout(&out), "no AI agent detected\n");
    }
}

#[test]
fn output_json_detected() {
    let out = run(
        &[
            ("CLAUDECODE", "1"),
            (
                "TRACEPARENT",
                "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
            ),
        ],
        &["-o", "json"],
    );
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(
        stdout(&out),
        concat!(
            r#"{"detected":true,"id":"claude-code","name":"Claude Code","#,
            r#""signal":{"type":"env","name":"CLAUDECODE","value":"1"},"#,
            r#""session_id":null,"trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","#,
            r#""traceparent":"00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"}"#,
            "\n"
        )
    );
}

#[test]
fn output_json_escapes_values() {
    let out = run(&[("AI_AGENT", "we\"ird\\name")], &["-o", "json"]);
    assert!(
        stdout(&out).contains(r#""value":"we\"ird\\name""#),
        "{}",
        stdout(&out)
    );
}

#[test]
fn output_json_not_detected() {
    if devin_marker_present() {
        return;
    }
    let out = run(&[], &["-o", "json"]);
    assert_eq!(out.status.code(), Some(1));
    assert_eq!(
        stdout(&out),
        "{\"detected\":false,\"id\":null,\"name\":null,\"signal\":null,\"session_id\":null,\"trace_id\":null,\"traceparent\":null}\n"
    );
}

#[test]
fn bare_output_defaults_to_id() {
    for args in [&["--output"][..], &["-o"]] {
        let out = run(&[("CLAUDECODE", "1")], args);
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(stdout(&out), "claude-code\n", "{args:?}");
    }
    // A following flag is not consumed as the format.
    let out = run(&[("CLAUDECODE", "1")], &["-o", "--output", "name"]);
    assert_eq!(stdout(&out), "Claude Code\n");
}

#[test]
fn usage_errors_exit_2() {
    for args in [
        &["--bogus"][..],
        &["-o", "yaml"],
        &["--output="],
        &["-o==json"],
    ] {
        let out = run(&[("CLAUDECODE", "1")], args);
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert!(out.stdout.is_empty());
        assert!(!out.stderr.is_empty());
    }
    // Single `=` in `-o=json` remains accepted.
    let out = run(&[("CLAUDECODE", "1")], &["-o=id"]);
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(stdout(&out), "claude-code\n");
}

#[test]
fn help_and_version_exit_0() {
    let out = run(&[], &["--help"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).contains("Usage: is-ai-agent"));
    let out = run(&[], &["-V"]);
    assert_eq!(
        stdout(&out),
        format!("is-ai-agent {}\n", env!("CARGO_PKG_VERSION"))
    );
}

#[test]
fn field_output_formats_session_trace_and_signal() {
    let env = [
        ("CLAUDECODE", "1"),
        ("CLAUDE_CODE_SESSION_ID", "sess-42"),
        (
            "TRACEPARENT",
            "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
        ),
    ];
    let out = run(&env, &["-o", "session-id"]);
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(stdout(&out), "sess-42\n");

    let out = run(&env, &["-o", "trace-id"]);
    assert_eq!(stdout(&out), "4bf92f3577b34da6a3ce929d0e0e4736\n");

    let out = run(&env, &["-o", "signal"]);
    assert_eq!(stdout(&out), "env CLAUDECODE=1\n");

    // Missing session/trace prints nothing while preserving exit status 0.
    let out = run(&[("CLAUDECODE", "1")], &["-o", "session-id"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).is_empty());
}

#[test]
fn is_and_known_filters_control_exit_status() {
    let out = run(&[("CLAUDECODE", "1")], &["--is", "claude-code"]);
    assert_eq!(out.status.code(), Some(0));

    let out = run(&[("CLAUDECODE", "1")], &["--is", "codex", "--is", "claude"]);
    assert_eq!(out.status.code(), Some(0));

    let out = run(&[("CLAUDECODE", "1")], &["--is=codex"]);
    assert_eq!(out.status.code(), Some(1));

    // Invalid agent identifier exits 2.
    let out = run(&[("CLAUDECODE", "1")], &["--is", "not-a-real-agent"]);
    assert_eq!(out.status.code(), Some(2));

    // `--known` rejects generic unknown fallback (`AGENT=1`).
    let out = run(&[("AGENT", "1")], &["--known"]);
    assert_eq!(out.status.code(), Some(1));
    let out = run(&[("CLAUDECODE", "1")], &["--known"]);
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn all_and_explain_surface_nested_agents_and_ignored_vars() {
    let env = [
        ("AI_AGENT", "cursor"),
        ("CLAUDECODE", "1"),
        ("AGENT", "false"),
        ("CURSOR_TRACE_ID", "trace-only"),
    ];
    let out = run(&env, &["--all", "-o", "id"]);
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(stdout(&out), "cursor\nclaude-code\n");

    let out = run(&env, &["--all", "-o", "json"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).starts_with('['));
    assert!(stdout(&out).contains(r#""id":"cursor""#));
    assert!(stdout(&out).contains(r#""id":"claude-code""#));

    let out = run(&env, &["--explain"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).contains("primary: Cursor (cursor)"));
    assert!(stdout(&out).contains("all_matches:"));
    assert!(stdout(&out).contains("ignored:"));
    assert!(stdout(&out).contains("AGENT=false"));

    let out = run(&env, &["--explain", "-o", "json"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).contains(r#""primary":{"detected":true"#));
    assert!(stdout(&out).contains(r#""ignored":[{"name":"AGENT""#));
}

#[test]
fn list_and_from_env0_and_no_fs_work() {
    let out = run(&[], &["--list"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).lines().any(|l| l == "claude-code"));
    assert!(stdout(&out).lines().any(|l| l == "kimi-code"));

    let out = run(&[], &["--list", "-o", "json"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).starts_with('['));
    assert!(stdout(&out).contains(r#""id":"claude-code""#));

    let env0 = b"PATH=/usr/bin\0KIMI_CODE_SESSION_ID=k-42\0";
    let out = run_with_stdin(&[("CLAUDECODE", "1")], &["--from-env0", "-o", "id"], env0);
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(stdout(&out), "kimi-code\n");

    let out = run_with_stdin(
        &[("CLAUDECODE", "1")],
        &["--from-env0", "-o", "session-id"],
        env0,
    );
    assert_eq!(stdout(&out), "k-42\n");

    // `--no-fs` succeeds cleanly even when no env vars are present.
    let out = run(&[], &["--no-fs", "-q"]);
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
}

#[test]
fn scrub_command_and_impersonate_command_work_end_to_end() {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_is-ai-agent"));
    cmd.arg("--no-fs")
        .env("CLAUDECODE", "1")
        .env("AI_AGENT", "cursor");
    scrub_command(&mut cmd);
    let out = cmd.output().expect("failed to run scrubbed child");
    assert_eq!(out.status.code(), Some(1));

    let mut cmd = Command::new(env!("CARGO_BIN_EXE_is-ai-agent"));
    cmd.args(["--no-fs", "-o", "id"])
        .env("CLAUDECODE", "1")
        .env("CURSOR_AGENT", "1");
    impersonate_command(&mut cmd, AgentId::KimiCode);
    let out = cmd.output().expect("failed to run impersonated child");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(stdout(&out), "kimi-code\n");
}
