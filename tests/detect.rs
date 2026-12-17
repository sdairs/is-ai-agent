use is_ai_agent::{Agent, AgentId, Signal, detect_with};

#[test]
fn public_api_detects_via_agent_var() {
    let agent: Agent = detect_with(
        |name| {
            if name == "AGENT" {
                Some("amp".into())
            } else {
                None
            }
        },
        |_| false,
    )
    .expect("agent detected");

    assert_eq!(agent.id, AgentId::Amp);
    assert_eq!(agent.name, "Amp");
    match agent.signal {
        Signal::EnvVar { name, value } => {
            assert_eq!(name, "AGENT");
            assert_eq!(value, "amp");
        }
        _ => panic!("expected env var signal"),
    }
}

#[test]
fn public_api_detects_via_tool_var() {
    let agent = detect_with(
        |name| {
            if name == "CLAUDECODE" {
                Some("1".into())
            } else {
                None
            }
        },
        |_| false,
    )
    .unwrap();

    assert_eq!(agent.id, AgentId::ClaudeCode);
}

#[test]
fn public_api_detects_via_file() {
    let agent = detect_with(|_| None, |p| p == "/opt/.devin").unwrap();
    assert_eq!(agent.id, AgentId::Devin);
}

#[test]
fn public_api_returns_none_with_no_signals() {
    assert!(detect_with(|_| None, |_| false).is_none());
}

fn captured_env(vars: &[(&str, &str)]) -> Option<Agent> {
    detect_with(
        |name| {
            vars.iter()
                .find(|(key, _)| *key == name)
                .map(|(_, value)| (*value).to_owned())
        },
        |_| false,
    )
}

fn assert_env_signal(agent: &Agent, name: &'static str, value: &str) {
    assert_eq!(
        agent.signal,
        Signal::EnvVar {
            name,
            value: value.to_owned(),
        }
    );
}

#[test]
fn generic_blank_and_false_values_are_ignored() {
    for var in ["AGENT", "AI_AGENT"] {
        for value in [
            "", " ", "\t\r\n", "0", "false", "no", "off", " FALSE ", "No", "oFf\n", "\t0 ",
        ] {
            assert!(
                captured_env(&[(var, value)]).is_none(),
                "{var}={value:?} must not establish identity"
            );
            let agent = captured_env(&[(var, value), ("CLAUDECODE", "1")]).unwrap();
            assert_eq!(agent.id, AgentId::ClaudeCode, "{var}={value:?}");
            assert_env_signal(&agent, "CLAUDECODE", "1");
        }
    }
    let agent = captured_env(&[("AGENT", "false"), ("AI_AGENT", "codex")]).unwrap();
    assert_eq!(agent.id, AgentId::Codex);
}

#[test]
fn unknown_names_and_bare_truth_remain_fallbacks_with_original_values() {
    for var in ["AGENT", "AI_AGENT"] {
        for value in ["1", "true", " TRUE ", "yes"] {
            let agent = captured_env(&[(var, value)]).unwrap();
            assert_eq!(agent.id, AgentId::Unknown, "{var}={value:?}");
            assert_env_signal(&agent, var, value);

            let agent = captured_env(&[(var, value), ("VTCODE", "1")]).unwrap();
            assert_eq!(agent.id, AgentId::VTCode, "{var}={value:?}");
        }
    }
    for value in ["unknown-harness", "  future-agent@1.0  "] {
        let agent = captured_env(&[("AI_AGENT", value)]).unwrap();
        assert_eq!(agent.id, AgentId::Unknown, "AI_AGENT={value:?}");
        assert_env_signal(&agent, "AI_AGENT", value);

        let agent = captured_env(&[("AI_AGENT", value), ("VTCODE", "1")]).unwrap();
        assert_eq!(agent.id, AgentId::VTCode, "AI_AGENT={value:?}");

        // Legacy AGENT is too generic to treat an unknown value as a name.
        assert!(
            captured_env(&[("AGENT", value)]).is_none(),
            "AGENT={value:?}"
        );
    }
    // An unknown AI_AGENT name outranks a bare true AGENT.
    let agent = captured_env(&[("AGENT", "1"), ("AI_AGENT", "inner-unknown")]).unwrap();
    assert_env_signal(&agent, "AI_AGENT", "inner-unknown");
    // A known AGENT is more informative than an unknown AI_AGENT fallback.
    let agent = captured_env(&[("AGENT", "hermes"), ("AI_AGENT", "inner-unknown")]).unwrap();
    assert_eq!(agent.id, AgentId::Hermes);
}

#[test]
fn known_generic_identity_prefers_ai_agent_over_agent() {
    let agent = captured_env(&[
        ("AGENT", "codex"),
        ("AI_AGENT", "hermes-agent"),
        ("HERMES_AGENT", "true"),
        ("HERMES_SESSION_ID", "hermes-session"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Hermes);
    assert_eq!(agent.session_id.as_deref(), Some("hermes-session"));
    assert_env_signal(&agent, "AI_AGENT", "hermes-agent");

    let agent = captured_env(&[
        ("AI_AGENT", "codex"),
        ("HERMES_AGENT", "true"),
        ("HERMES_SESSION_ID", "hermes-session"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Codex);
    assert_eq!(agent.session_id, None);
    assert_env_signal(&agent, "AI_AGENT", "codex");
}

#[test]
fn removed_config_credential_and_workspace_signals_do_not_detect() {
    for (var, value) in [
        ("COPILOT_GITHUB_TOKEN", "synthetic-token-do-not-log"),
        ("COPILOT_MODEL", "example-model"),
        ("COPILOT_ALLOW_ALL", "1"),
        ("REPL_ID", "workspace-id"),
        ("REPLIT_MODE", "assistant"),
        ("GROK_AGENT", "custom-profile"),
    ] {
        assert!(captured_env(&[(var, value)]).is_none(), "{var}");
    }
}

#[test]
fn ignored_copilot_token_never_enters_the_public_result() {
    let token = "synthetic-token-do-not-log";
    for (var, value, expected) in [
        ("COPILOT_CLI", "1", AgentId::GitHubCopilot),
        ("VTCODE", "1", AgentId::VTCode),
        ("AI_AGENT", "codex", AgentId::Codex),
    ] {
        let agent = captured_env(&[("COPILOT_GITHUB_TOKEN", token), (var, value)]).unwrap();
        assert_eq!(agent.id, expected);
        assert_env_signal(&agent, var, value);
        assert_eq!(agent.session_id, None);
        assert_eq!(agent.traceparent, None);
        assert!(!format!("{agent:?}").contains(token));
    }
}

#[test]
fn new_exact_markers_accept_only_the_documented_literal_value() {
    for (var, value, id) in [
        ("DSH_SHELL", "1", AgentId::DeepSeekHarness),
        ("HERMES_AGENT", "true", AgentId::Hermes),
        ("OPENCLAW_SHELL", "exec", AgentId::OpenClaw),
        ("KILO", "1", AgentId::KiloCode),
        ("VTCODE", "1", AgentId::VTCode),
        ("CLAUDE_CODE_CHILD_SESSION", "1", AgentId::ClaudeCode),
        ("GROK_AGENT", "1", AgentId::GrokBuild),
        ("OMPCODE", "1", AgentId::OhMyPi),
        ("DEEPAGENTS_CODE", "1", AgentId::DeepAgents),
    ] {
        let agent = captured_env(&[(var, value)]).unwrap();
        assert_eq!(agent.id, id, "{var}");
        assert_env_signal(&agent, var, value);
        for incorrect in [
            "",
            " ",
            "0",
            "false",
            "TRUE",
            "EXEC",
            "arbitrary",
            "1 ",
            " true",
            "exec\n",
        ] {
            assert!(
                captured_env(&[(var, incorrect)]).is_none(),
                "{var}={incorrect:?} must not match"
            );
        }
    }
}

#[test]
fn openclaw_non_exec_shell_modes_do_not_detect() {
    for mode in ["tui-local", "acp-client", "acp", "exec-client"] {
        assert!(
            captured_env(&[("OPENCLAW_SHELL", mode)]).is_none(),
            "{mode}"
        );
    }
}

#[test]
fn opaque_identity_values_require_nonblank_and_preserve_the_original() {
    for (var, id, has_session) in [
        ("HERMES_SESSION_ID", AgentId::Hermes, true),
        ("GROK_SESSION_ID", AgentId::GrokBuild, true),
        ("PI_SESSION_ID", AgentId::Pi, true),
        ("CODEX_SESSION_ID", AgentId::Codex, false),
        ("JUNIE_SHIM_PATH", AgentId::Junie, false),
        ("FACTORY_SESSION_ID", AgentId::Droid, true),
        ("DROID_PROTECTED_PID", AgentId::Droid, false),
        ("KIRO_SESSION_ID", AgentId::Kiro, true),
        ("FREEHAND_SESSION", AgentId::Freehand, false),
        (
            "__MAVIS_MCODE_TOOLS_BROKER_ENDPOINT",
            AgentId::MiniMaxCode,
            false,
        ),
    ] {
        for blank in ["", " ", "\t\r\n"] {
            assert!(captured_env(&[(var, blank)]).is_none(), "{var}={blank:?}");
        }
        for opaque in ["opaque-id-or-path", "  opaque-id-or-path\t"] {
            let agent = captured_env(&[(var, opaque)]).unwrap();
            assert_eq!(agent.id, id, "{var}");
            assert_env_signal(&agent, var, opaque);
            assert_eq!(
                agent.session_id.as_deref(),
                has_session.then_some(opaque),
                "{var}"
            );
        }
    }
}

#[test]
fn deepseek_session_requires_identity_and_never_uses_the_pty_id() {
    for session in [
        None,
        Some(""),
        Some(" \t"),
        Some("session-1"),
        Some(" session-2 "),
    ] {
        let mut vars = vec![("DSH_SHELL", "1"), ("DSH_PTY_SESSION_ID", "pty-only")];
        if let Some(value) = session {
            vars.push(("DSH_SESSION_ID", value));
        }
        let agent = captured_env(&vars).unwrap();
        assert_eq!(agent.id, AgentId::DeepSeekHarness);
        assert_eq!(
            agent.session_id.as_deref(),
            session.filter(|value| !value.trim().is_empty())
        );
    }
    for var in [
        "DSH_SESSION_ID",
        "DSH_PTY_SESSION_ID",
        "DSH_HOME",
        "DSH_PROFILE",
        "DSH_PROFILE_DIR",
        "DEEPSEEK_API_KEY",
    ] {
        assert!(captured_env(&[(var, "synthetic-value")]).is_none(), "{var}");
    }
    let agent = captured_env(&[("AGENT", "dsh"), ("DSH_SESSION_ID", "session-3")]).unwrap();
    assert_eq!(agent.id, AgentId::DeepSeekHarness);
    assert_eq!(agent.session_id.as_deref(), Some("session-3"));
}

#[test]
fn new_session_sources_work_with_explicit_identity_and_ignore_blank_ids() {
    for (slug, session_var, id) in [
        (
            "deepseek-harness",
            "DSH_SESSION_ID",
            AgentId::DeepSeekHarness,
        ),
        ("hermes-agent", "HERMES_SESSION_ID", AgentId::Hermes),
        ("grok-build", "GROK_SESSION_ID", AgentId::GrokBuild),
        ("pi", "PI_SESSION_ID", AgentId::Pi),
    ] {
        for session in ["", " \t", "session-1", " session-2 "] {
            let agent = captured_env(&[("AI_AGENT", slug), (session_var, session)]).unwrap();
            assert_eq!(agent.id, id);
            assert_eq!(
                agent.session_id.as_deref(),
                (!session.trim().is_empty()).then_some(session)
            );
            assert_env_signal(&agent, "AI_AGENT", slug);
        }
    }
}

#[test]
fn hermes_prefers_its_execution_marker_to_the_older_session_fallback() {
    let agent =
        captured_env(&[("HERMES_AGENT", "true"), ("HERMES_SESSION_ID", "hermes-1")]).unwrap();
    assert_eq!(agent.id, AgentId::Hermes);
    assert_eq!(agent.session_id.as_deref(), Some("hermes-1"));
    assert_env_signal(&agent, "HERMES_AGENT", "true");

    let agent =
        captured_env(&[("HERMES_AGENT", "false"), ("HERMES_SESSION_ID", "hermes-1")]).unwrap();
    assert_eq!(agent.id, AgentId::Hermes);
    assert_env_signal(&agent, "HERMES_SESSION_ID", "hermes-1");
}

#[test]
fn pi_session_fallback_agrees_with_its_existing_marker() {
    let agent =
        captured_env(&[("PI_CODING_AGENT", "true"), ("PI_SESSION_ID", "pi-session")]).unwrap();
    assert_eq!(agent.id, AgentId::Pi);
    assert_eq!(agent.session_id.as_deref(), Some("pi-session"));
}

#[test]
fn codex_root_and_thread_ids_keep_distinct_correlation_semantics() {
    for (root, thread, expected_session) in [
        (Some("root-1"), None, None),
        (None, Some("thread-1"), Some("thread-1")),
        (Some("root-1"), Some("thread-1"), Some("thread-1")),
    ] {
        let mut vars = Vec::new();
        if let Some(value) = root {
            vars.push(("CODEX_SESSION_ID", value));
        }
        if let Some(value) = thread {
            vars.push(("CODEX_THREAD_ID", value));
        }
        let agent = captured_env(&vars).unwrap();
        assert_eq!(agent.id, AgentId::Codex);
        assert_eq!(agent.session_id.as_deref(), expected_session);
    }
}

#[test]
fn routing_run_and_trace_metadata_are_not_new_conversation_ids() {
    for (identity, value, extra, id) in [
        ("KILO", "1", "KILO_RUN_ID", AgentId::KiloCode),
        (
            "HERMES_AGENT",
            "true",
            "HERMES_SESSION_THREAD_ID",
            AgentId::Hermes,
        ),
        (
            "JUNIE_SHIM_PATH",
            "/synthetic/junie",
            "MATTERHORN_SESSION_ID",
            AgentId::Junie,
        ),
        (
            "DSH_SHELL",
            "1",
            "DSH_PTY_SESSION_ID",
            AgentId::DeepSeekHarness,
        ),
    ] {
        let agent = captured_env(&[
            (identity, value),
            (extra, "unrelated-id"),
            (
                "TRACEPARENT",
                "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            ),
        ])
        .unwrap();
        assert_eq!(agent.id, id);
        assert_eq!(agent.session_id, None, "{extra}");
        assert_eq!(agent.trace_id(), Some("0af7651916cd43dd8448eb211c80319c"));
    }
}

#[test]
fn new_generic_names_display_names_and_canonical_slugs_round_trip() {
    for (id, name, slug, aliases) in [
        (
            AgentId::DeepSeekHarness,
            "DeepSeek Harness",
            "deepseek-harness",
            &["deepseek-harness", "dsh"][..],
        ),
        (
            AgentId::Hermes,
            "Hermes Agent",
            "hermes-agent",
            &["hermes-agent", "hermes"][..],
        ),
        (AgentId::OpenClaw, "OpenClaw", "openclaw", &["openclaw"][..]),
        (
            AgentId::GrokBuild,
            "Grok Build",
            "grok-build",
            &["grok-build"][..],
        ),
        (
            AgentId::KiloCode,
            "Kilo Code",
            "kilo-code",
            &["kilo-code", "kilo", "kilocode"][..],
        ),
        (AgentId::Junie, "Junie", "junie", &["junie"][..]),
        (AgentId::VTCode, "VTCode", "vtcode", &["vtcode"][..]),
    ] {
        assert_eq!(id.as_str(), slug);
        for var in ["AGENT", "AI_AGENT"] {
            for alias in aliases {
                for value in [
                    (*alias).to_owned(),
                    format!("{alias}@1.2.3"),
                    format!("{alias}_1.2.3_cli"),
                    format!(" {} ", alias.to_ascii_uppercase()),
                ] {
                    let agent = captured_env(&[(var, &value)]).unwrap();
                    assert_eq!(agent.id, id, "{var}={value}");
                    assert_eq!(agent.name, name, "{var}={value}");
                    assert_env_signal(&agent, var, &value);
                }
            }
        }
    }
}

#[test]
fn copilot_whole_name_aliases_and_removed_rule_identities_remain_supported() {
    for (value, id) in [
        ("github_copilot_app_agent", AgentId::GitHubCopilot),
        ("github_copilot_cloud_agent", AgentId::GitHubCopilot),
        ("github_copilot_vscode_agent", AgentId::GitHubCopilot),
        ("grok", AgentId::GrokCli),
        ("grok-cli", AgentId::GrokCli),
        ("replit", AgentId::Replit),
    ] {
        for var in ["AGENT", "AI_AGENT"] {
            let agent = captured_env(&[(var, value)]).unwrap();
            assert_eq!(agent.id, id, "{var}={value}");
        }
    }
    assert_eq!(AgentId::GrokCli.as_str(), "grok-cli");
    assert_eq!(AgentId::Replit.as_str(), "replit");
}

#[test]
fn kilo_identity_precedes_inherited_opencode_and_generic_truth() {
    let agent = captured_env(&[("AGENT", "1"), ("KILO", "1"), ("OPENCODE", "1")]).unwrap();
    assert_eq!(agent.id, AgentId::KiloCode);
    assert_env_signal(&agent, "KILO", "1");

    let agent = captured_env(&[("KILO", "true"), ("OPENCODE", "1")]).unwrap();
    assert_eq!(agent.id, AgentId::OpenCode);

    let agent = captured_env(&[("AGENT", "opencode"), ("KILO", "1"), ("OPENCODE", "1")]).unwrap();
    assert_eq!(agent.id, AgentId::OpenCode);
    assert_env_signal(&agent, "AGENT", "opencode");
}

#[test]
fn claude_child_marker_preserves_derivative_and_cowork_precedence() {
    for (var, value, id) in [
        ("AMP_CURRENT_THREAD_ID", "amp-thread", AgentId::Amp),
        ("CODEBUDDY", "1", AgentId::CodeBuddy),
        ("CLAUDE_CODE_IS_COWORK", "1", AgentId::Cowork),
    ] {
        let agent = captured_env(&[
            (var, value),
            ("CLAUDE_CODE_CHILD_SESSION", "1"),
            ("CLAUDECODE", "1"),
        ])
        .unwrap();
        assert_eq!(agent.id, id, "{var}");
    }
    let agent = captured_env(&[("CLAUDE_CODE_CHILD_SESSION", "1"), ("CLAUDECODE", "1")]).unwrap();
    assert_env_signal(&agent, "CLAUDE_CODE_CHILD_SESSION", "1");

    let agent = captured_env(&[
        ("AI_AGENT", "claude-code_2.1.0_cli"),
        ("CLAUDE_CODE_IS_COWORK", "1"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Cowork);

    let agent = captured_env(&[
        ("AMP_CURRENT_THREAD_ID", "amp-thread"),
        ("CLAUDE_CODE_IS_COWORK", "1"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Amp);
}

#[test]
fn gemini_derivatives_keep_their_existing_precedence() {
    for (var, value, id) in [
        ("QWEN_CODE", "1", AgentId::QwenCode),
        ("VECLI_SANDBOX", "1", AgentId::VeCli),
        ("VECLI_DIR", "/synthetic/vecli", AgentId::VeCli),
    ] {
        let agent = captured_env(&[(var, value), ("GEMINI_CLI", "1")]).unwrap();
        assert_eq!(agent.id, id, "{var}");
    }
}

#[test]
fn guarded_cursor_signals_do_not_expand_into_bare_trace_detection() {
    assert!(captured_env(&[("CURSOR_TRACE_ID", "trace-id")]).is_none());
    assert!(captured_env(&[("CURSOR_TRACE_ID", "trace-id"), ("PAGER", "cat")]).is_none());
    assert!(captured_env(&[("CURSOR_EXTENSION_HOST_ROLE", "ui")]).is_none());

    let agent = captured_env(&[
        ("CURSOR_TRACE_ID", "trace-id"),
        ("PAGER", "head -n 10000 | cat"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Cursor);
    assert_eq!(agent.session_id.as_deref(), Some("trace-id"));

    let agent = captured_env(&[
        ("CURSOR_AGENT", "1"),
        ("CURSOR_EXTENSION_HOST_ROLE", "agent-exec"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::CursorCli);
}

#[test]
fn openhands_explicit_identity_and_guarded_prompt_markers_still_work() {
    let agent = captured_env(&[("AI_AGENT", "openhands")]).unwrap();
    assert_eq!(agent.id, AgentId::OpenHands);
    for var in ["PS1", "PROMPT_COMMAND"] {
        let agent = captured_env(&[("AGENT", "1"), (var, "###PS1JSON###{}###PS1END###")]).unwrap();
        assert_eq!(agent.id, AgentId::OpenHands);
        assert!(captured_env(&[(var, "ordinary interactive prompt")]).is_none());
    }
}

#[test]
fn deferred_configuration_and_metadata_do_not_establish_identity() {
    for (var, value) in [
        ("QWEN_CODE_NO_RELAUNCH", "true"),
        ("QWEN_LIVE_HARNESS_CONFIG", "/synthetic/config"),
        ("QWEN_LIVE_HARNESS_API_KEY", "synthetic-key"),
        ("QWEN_CODE_MODEL", "example-model"),
        ("CODEX_VERSION", "0.156.1"),
        ("CODEX_PERMISSION_PROFILE", "workspace-write"),
        ("JUNIE_DATA", "/synthetic/junie"),
        ("MATTERHORN_SESSION_ID", "matterhorn-session"),
        ("KILO_RUN_ID", "kilo-run"),
        ("HERMES_SESSION_THREAD_ID", "messaging-thread"),
        ("PI_MODEL", "example-model"),
        ("PI_PROVIDER", "example-provider"),
        ("PI_CODING_AGENT_DIR", "/synthetic/pi"),
        ("GEMINI_CLI_SESSION_ID", "not-a-supported-export"),
        ("CRUSH_SESSION_ID", "hook-only-not-identity"),
        ("AGENT_SESSION_ID", "generic-not-identity"),
        (
            "TRACEPARENT",
            "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
        ),
    ] {
        assert!(captured_env(&[(var, value)]).is_none(), "{var}");
    }
    // A delegating product's launch plumbing does not override the executor.
    let agent = captured_env(&[
        ("QWEN_CODE_NO_RELAUNCH", "true"),
        ("CODEX_SESSION_ID", "root-session"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Codex);
}

#[test]
fn opencode_v2_goose_and_crush_session_ids_respect_scope_and_nonblank() {
    // OpenCode v2 exports OPENCODE_SESSION_ID on shell-tool commands.
    for blank in ["", " \t\n"] {
        assert!(captured_env(&[("OPENCODE_SESSION_ID", blank)]).is_none());
    }
    let agent = captured_env(&[("OPENCODE", "1"), ("OPENCODE_SESSION_ID", "oc-sess-1")]).unwrap();
    assert_eq!(agent.id, AgentId::OpenCode);
    assert_eq!(agent.session_id.as_deref(), Some("oc-sess-1"));

    // OPENCODE_SESSION_ID alone also identifies OpenCode, while KILO=1 still wins.
    let agent = captured_env(&[("OPENCODE_SESSION_ID", "oc-sess-2")]).unwrap();
    assert_eq!(agent.id, AgentId::OpenCode);
    assert_eq!(agent.session_id.as_deref(), Some("oc-sess-2"));
    let agent = captured_env(&[("KILO", "1"), ("OPENCODE_SESSION_ID", "oc-sess-2")]).unwrap();
    assert_eq!(agent.id, AgentId::KiloCode);
    assert_eq!(agent.session_id, None);

    // Goose v1.60+ restores AGENT=goose / GOOSE_TERMINAL=1; AGENT_SESSION_ID
    // resolves only after Goose identity is established.
    let agent = captured_env(&[
        ("AGENT", "goose"),
        ("GOOSE_TERMINAL", "1"),
        ("AGENT_SESSION_ID", "20261128_1"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::Goose);
    assert_eq!(agent.session_id.as_deref(), Some("20261128_1"));
    let agent = captured_env(&[("GOOSE_TERMINAL", "1"), ("AGENT_SESSION_ID", "   ")]).unwrap();
    assert_eq!(agent.id, AgentId::Goose);
    assert_eq!(agent.session_id, None);

    // Crush exports CRUSH_SESSION_ID to hook subprocesses.
    let agent = captured_env(&[("CRUSH", "1"), ("CRUSH_SESSION_ID", "crush-sess-1")]).unwrap();
    assert_eq!(agent.id, AgentId::Crush);
    assert_eq!(agent.session_id.as_deref(), Some("crush-sess-1"));
    let agent = captured_env(&[("CRUSH", "1"), ("CRUSH_SESSION_ID", " \t")]).unwrap();
    assert_eq!(agent.id, AgentId::Crush);
    assert_eq!(agent.session_id, None);
}

#[test]
fn session_and_trace_metadata_are_fresh_on_every_detection_call() {
    for (slug, session_var, id) in [
        ("qwen-code", "QWEN_CODE_SESSION_ID", AgentId::QwenCode),
        ("pi", "PI_SESSION_ID", AgentId::Pi),
        ("hermes-agent", "HERMES_SESSION_ID", AgentId::Hermes),
        ("grok-build", "GROK_SESSION_ID", AgentId::GrokBuild),
        (
            "deepseek-harness",
            "DSH_SESSION_ID",
            AgentId::DeepSeekHarness,
        ),
        ("codex", "CODEX_THREAD_ID", AgentId::Codex),
    ] {
        for (session, trace) in [
            (
                "session-one",
                "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            ),
            (
                "session-two",
                "00-1234567890abcdef1234567890abcdef-b7ad6b7169203331-01",
            ),
        ] {
            let agent = captured_env(&[
                ("AI_AGENT", slug),
                (session_var, session),
                ("TRACEPARENT", trace),
            ])
            .unwrap();
            assert_eq!(agent.id, id);
            assert_eq!(agent.session_id.as_deref(), Some(session));
            assert_eq!(agent.traceparent.as_deref(), Some(trace));
        }
        let agent = captured_env(&[("AI_AGENT", slug)]).unwrap();
        assert_eq!(agent.session_id, None);
        assert_eq!(agent.traceparent, None);
    }
}

#[test]
fn captured_new_harness_shapes_resolve_without_borrowing_unrelated_ids() {
    // Synthetic values preserve the relevant combinations in observed.json;
    // these fixtures do not claim to run the actual harnesses.
    struct Case {
        vars: &'static [(&'static str, &'static str)],
        id: AgentId,
        session: Option<&'static str>,
    }
    for case in [
        Case {
            vars: &[
                ("DSH_SHELL", "1"),
                ("DSH_SESSION_ID", "deepseek-session"),
                ("DSH_HOME", "/synthetic/dsh"),
            ],
            id: AgentId::DeepSeekHarness,
            session: Some("deepseek-session"),
        },
        Case {
            vars: &[
                ("AI_AGENT", "hermes-agent"),
                ("HERMES_AGENT", "true"),
                ("HERMES_SESSION_ID", "hermes-session"),
                ("HERMES_HOME", "/synthetic/hermes"),
            ],
            id: AgentId::Hermes,
            session: Some("hermes-session"),
        },
        Case {
            vars: &[
                ("JUNIE_SHIM_PATH", "/synthetic/junie-shim"),
                ("JUNIE_DATA", "/synthetic/junie"),
                ("MATTERHORN_SESSION_ID", "matterhorn-session"),
            ],
            id: AgentId::Junie,
            session: None,
        },
        Case {
            vars: &[
                ("KILO", "1"),
                ("OPENCODE", "1"),
                ("AGENT", "1"),
                ("KILO_RUN_ID", "kilo-run"),
            ],
            id: AgentId::KiloCode,
            session: None,
        },
        Case {
            vars: &[
                ("OPENCLAW_SHELL", "exec"),
                ("OPENCLAW_CLI", "1"),
                ("OPENCLAW_STATE_DIR", "/synthetic/openclaw"),
            ],
            id: AgentId::OpenClaw,
            session: None,
        },
        Case {
            vars: &[("VTCODE", "1"), ("VTCODE_TRUST_WORKSPACE", "full-auto")],
            id: AgentId::VTCode,
            session: None,
        },
    ] {
        let agent = captured_env(case.vars).unwrap();
        assert_eq!(agent.id, case.id);
        assert_eq!(agent.session_id.as_deref(), case.session, "{:?}", case.id);
    }
}

#[test]
fn captured_goose_and_cline_gaps_do_not_promote_ambiguous_ancestry() {
    // Goose adds only a generic session ID to its configured environment.
    assert!(
        captured_env(&[
            ("AGENT_SESSION_ID", "goose-session"),
            ("GOOSE_MODE", "auto"),
            ("GOOSE_MODEL", "example-model"),
            ("GOOSE_PROVIDER", "openai"),
            ("GOOSE_DISABLE_KEYRING", "1"),
        ])
        .is_none()
    );
    // Cline's agent and non-agent dependency child share these launch variables.
    assert!(
        captured_env(&[
            ("CLINE_WRAPPER_PATH", "/synthetic/cline/bin/cline"),
            (
                "CLINE_CONNECTOR_CLI_LAUNCH",
                r#"{"launcher":"/synthetic/cline","connectArgsPrefix":["connect"],"cwd":"/work"}"#
            ),
            ("NODE_EXTRA_CA_CERTS", "/synthetic/cline/certs.pem"),
        ])
        .is_none()
    );
}

#[test]
fn tier1_agents_detect_with_expected_predicates_and_sessions() {
    // Kimi Code
    assert!(captured_env(&[("KIMI_CODE_SESSION_ID", "  ")]).is_none());
    let agent = captured_env(&[("KIMI_CODE_SESSION_ID", "kimi-sess-1")]).unwrap();
    assert_eq!(agent.id, AgentId::KimiCode);
    assert_eq!(agent.session_id.as_deref(), Some("kimi-sess-1"));

    // Mistral Vibe (exact "1")
    for bad in ["", " ", "0", "true", "1 "] {
        assert!(captured_env(&[("VIBE_SESSION", bad)]).is_none(), "{bad:?}");
    }
    let agent = captured_env(&[("VIBE_SESSION", "1")]).unwrap();
    assert_eq!(agent.id, AgentId::MistralVibe);
    assert_eq!(agent.session_id, None);

    // Letta Code
    let agent = captured_env(&[
        ("LETTA_AGENT_ID", "agent-42"),
        ("LETTA_CONVERSATION_ID", "conv-99"),
    ])
    .unwrap();
    assert_eq!(agent.id, AgentId::LettaCode);
    assert_eq!(agent.session_id.as_deref(), Some("conv-99"));
    let agent = captured_env(&[("LETTA_CONVERSATION_ID", "conv-only")]).unwrap();
    assert_eq!(agent.id, AgentId::LettaCode);
    assert_eq!(agent.session_id.as_deref(), Some("conv-only"));

    // Autohand Code (exact "1")
    assert!(captured_env(&[("AUTOHAND_CLI", "true")]).is_none());
    let agent = captured_env(&[("AUTOHAND_CLI", "1")]).unwrap();
    assert_eq!(agent.id, AgentId::Autohand);

    // Vercel Labs fx
    assert!(captured_env(&[("FX_SESSION_ID", "   ")]).is_none());
    let agent = captured_env(&[("AI_AGENT", "fx"), ("FX_SESSION_ID", "fx-sess-1")]).unwrap();
    assert_eq!(agent.id, AgentId::Fx);
    assert_eq!(agent.name, "fx");
    assert_eq!(agent.session_id.as_deref(), Some("fx-sess-1"));
    for var in [
        "FX_SESSION_ID",
        "FX_AGENT",
        "FX_PARENT_SESSION_ID",
        "FX_BIN",
    ] {
        let agent = captured_env(&[(var, "val")]).unwrap();
        assert_eq!(agent.id, AgentId::Fx, "var={var}");
    }
    for config_var in ["FX_HOME", "FX_MODEL", "FX_THEME", "FX_PROVIDER"] {
        assert!(captured_env(&[(config_var, "x")]).is_none(), "{config_var}");
    }
}

#[test]
fn tier2_cli_and_cloud_agents_detect_and_extract_sessions() {
    for (vars, expected_id, expected_session) in [
        (
            &[("MIMOCODE", "1"), ("AGENT", "1")][..],
            AgentId::MimoCode,
            None,
        ),
        (&[("MIMOCODE_PID", "1234")][..], AgentId::MimoCode, None),
        (
            &[("QODER_CLI", "1"), ("QODER_SESSION_ID", "q-sess")][..],
            AgentId::QoderCli,
            Some("q-sess"),
        ),
        (
            &[("QODERCN_CLI", "1"), ("QODERCN_SESSION_ID", "qcn-sess")][..],
            AgentId::QoderCli,
            Some("qcn-sess"),
        ),
        (
            &[("MAVIS_SESSION_TRANSFER_CLIENT", "/opt/mavis")][..],
            AgentId::MiniMaxCode,
            None,
        ),
        (&[("MUSE_RELEASE_INFO", "0")][..], AgentId::MuseCode, None),
        (
            &[("ZCODE_SESSION_ID", "zc-1")][..],
            AgentId::ZCode,
            Some("zc-1"),
        ),
        (&[("DROID_CLI", "1")][..], AgentId::Droid, None),
        (&[("DROID_PLUGIN_ROOT", "/p")][..], AgentId::Droid, None),
        (
            &[("OMP_BASH_SESSION", "s@12"), ("PI_SESSION_ID", "pi-s")][..],
            AgentId::OhMyPi,
            Some("pi-s"),
        ),
        (
            &[("PI_TOOL_CALL_ID", "tc-1"), ("PI_SESSION_ID", "pi-s")][..],
            AgentId::OhMyPi,
            Some("pi-s"),
        ),
        (&[("OR_APP_NAME", "Aider")][..], AgentId::Aider, None),
        (
            &[
                ("CODEWHALE_AGENT_PROJECT", "/work"),
                ("CODEWHALE_AGENT_THREAD_ID", "cw-t1"),
            ][..],
            AgentId::CodeWhale,
            Some("cw-t1"),
        ),
        (
            &[("AI_AGENT", "sandbase-harness")][..],
            AgentId::SandBaseHarness,
            None,
        ),
        (
            &[("SAND_AGENT", "1"), ("CURSOR_CONVERSATION_ID", "gb-c1")][..],
            AgentId::GrokBot,
            Some("gb-c1"),
        ),
        (
            &[
                ("CURSOR_AGENT", "1"),
                ("SAND_MANIFEST_V2", "1"),
                ("SAND_SUPERVISOR_ENABLED", "1"),
            ][..],
            AgentId::GrokBot,
            None,
        ),
        (
            &[("SAND_BOX_BOOT_ID", "boot-1")][..],
            AgentId::GrokBot,
            None,
        ),
        (
            &[("QODER_WORK_INTEGRATION_PRODUCT", "qwenworkcn")][..],
            AgentId::QwenWork,
            None,
        ),
        (
            &[("QODERWORK_EXECUTION_ENV", "desktop")][..],
            AgentId::QwenWork,
            None,
        ),
        (
            &[("WORKBUDDY_APPLICATION_NAME", "WorkBuddy")][..],
            AgentId::WorkBuddy,
            None,
        ),
        (
            &[("JARVIS_IS_ASSIGNED", "1"), ("JARVIS_SESSION_ID", "j-1")][..],
            AgentId::Muse,
            Some("j-1"),
        ),
        (
            &[("HATCH_API_SOCKET", "/tmp/h.sock")][..],
            AgentId::Muse,
            None,
        ),
        (
            &[("MANUS_OPERATOR_PLATFORM", "mac")][..],
            AgentId::Cue,
            None,
        ),
        (
            &[("MANUS_ADDON_RUNTIME_SPEC_PATH", "/etc/spec")][..],
            AgentId::Manus,
            None,
        ),
        (
            &[("DOUBAO_OFFICE_AGENT_NAME", "assistant")][..],
            AgentId::DoubaoWork,
            None,
        ),
        (
            &[("APODEX_SESSION_ID", "20260812-react")][..],
            AgentId::FrontierAgent,
            Some("20260812-react"),
        ),
        (&[("DEVIN_DIR", "/home/devin")][..], AgentId::Devin, None),
        (
            &[("INSTINCT_OUTER_TOOL_USE_ID", "tu-1")][..],
            AgentId::Instinct,
            None,
        ),
        (&[("TODAY_ENV", "production")][..], AgentId::Today, None),
        (
            &[("GEMINI_WORKSPACE_DIR", "/tmp/ws")][..],
            AgentId::GeminiTasks,
            None,
        ),
        (
            &[("HOME", "/home/jules"), ("USER", "swebot")][..],
            AgentId::Jules,
            None,
        ),
        (
            &[("TERM_PROGRAM", "zed"), ("PAGER", ""), ("GIT_PAGER", "cat")][..],
            AgentId::Zed,
            None,
        ),
        (
            &[("WINDSURF_CASCADE_TERMINAL", "1")][..],
            AgentId::Windsurf,
            None,
        ),
        (&[("ASTRBOT_CLI", "1")][..], AgentId::AstrBot, None),
        (&[("ROO_ACTIVE", "1")][..], AgentId::RooCode, None),
        (
            &[
                ("ANTIGRAVITY_CLI_ALIAS", "ag"),
                ("ANTIGRAVITY_TRAJECTORY_ID", "traj-1"),
            ][..],
            AgentId::Antigravity,
            Some("traj-1"),
        ),
        (
            &[("KIRO_AGENT_PATH", "/k"), ("KIRO_SESSION_ID", "k-s1")][..],
            AgentId::Kiro,
            Some("k-s1"),
        ),
        (
            &[
                ("CURSOR_AGENT", "1"),
                ("CURSOR_CONVERSATION_ID", "conv-1"),
                ("CURSOR_TRACE_ID", "trace-1"),
            ][..],
            AgentId::Cursor,
            Some("conv-1"),
        ),
    ] {
        let agent = captured_env(vars).expect("expected agent detection");
        assert_eq!(agent.id, expected_id, "vars={vars:?}");
        assert_eq!(
            agent.session_id.as_deref(),
            expected_session,
            "vars={vars:?}"
        );
    }
}

#[test]
fn new_agent_fork_and_sandbox_precedence_rules_hold() {
    // WorkBuddy > CodeBuddy > Claude Code
    assert_eq!(
        captured_env(&[
            ("WORKBUDDY_APP_NAME", "WorkBuddy"),
            ("CODEBUDDY", "1"),
            ("CLAUDECODE", "1"),
        ])
        .unwrap()
        .id,
        AgentId::WorkBuddy
    );
    // QwenWork > Qoder CLI > Claude Code, and QwenWork > Qwen Code
    assert_eq!(
        captured_env(&[
            ("QODER_WORK_INTEGRATION_PRODUCT", "qwenworkcn"),
            ("QODER_CLI", "1"),
            ("QWEN_CODE", "1"),
            ("CLAUDECODE", "1"),
        ])
        .unwrap()
        .id,
        AgentId::QwenWork
    );
    // Qoder CLI > Claude Code (Qoder injects CLAUDECODE=1)
    assert_eq!(
        captured_env(&[("QODER_CLI", "1"), ("CLAUDECODE", "1")])
            .unwrap()
            .id,
        AgentId::QoderCli
    );
    // ZCode > Claude Code (ZCode dual-writes CLAUDE_CODE_SESSION_ID)
    assert_eq!(
        captured_env(&[
            ("ZCODE_SESSION_ID", "zc-1"),
            ("CLAUDE_CODE_SESSION_ID", "zc-1"),
        ])
        .unwrap()
        .id,
        AgentId::ZCode
    );
    // Oh My Pi > Pi (Oh My Pi sets PI_SESSION_ID)
    assert_eq!(
        captured_env(&[("OMP_BASH_SESSION", "s@1"), ("PI_SESSION_ID", "s")])
            .unwrap()
            .id,
        AgentId::OhMyPi
    );
    // MiMo Code > OpenCode
    assert_eq!(
        captured_env(&[("MIMOCODE", "1"), ("OPENCODE", "1")])
            .unwrap()
            .id,
        AgentId::MimoCode
    );
    // Grok Bot > Cursor / Cursor CLI
    assert_eq!(
        captured_env(&[
            ("SAND_AGENT", "1"),
            ("CURSOR_AGENT", "1"),
            ("CURSOR_EXTENSION_HOST_ROLE", "agent-exec"),
        ])
        .unwrap()
        .id,
        AgentId::GrokBot
    );
    // Grok Build > Claude Code
    assert_eq!(
        captured_env(&[("GROK_AGENT", "1"), ("CLAUDECODE", "1")])
            .unwrap()
            .id,
        AgentId::GrokBuild
    );
    // Oh My Pi > Claude Code and Pi
    assert_eq!(
        captured_env(&[
            ("OMPCODE", "1"),
            ("CLAUDECODE", "1"),
            ("PI_SESSION_ID", "01a283c5-0ebb-739e-9ae1-15be35a92f1d"),
        ])
        .unwrap()
        .id,
        AgentId::OhMyPi
    );
    // Cue > Manus
    assert_eq!(
        captured_env(&[
            ("MANUS_OPERATOR_PLATFORM", "mac"),
            ("MANUS_ADDON_RUNTIME_SPECS_REVISION", "r1"),
        ])
        .unwrap()
        .id,
        AgentId::Cue
    );
    // Outer sandbox/VM/terminal fallbacks defer to explicit CLI agents
    assert_eq!(
        captured_env(&[
            ("CLAUDECODE", "1"),
            ("DEVIN_DIR", "/home/devin"),
            ("INSTINCT_OUTER_TOOL_USE_ID", "tu-1"),
            ("TODAY_ENV", "production"),
            ("GEMINI_WORKSPACE_DIR", "/tmp/ws"),
            ("HOME", "/home/jules"),
            ("USER", "swebot"),
            ("TERM_PROGRAM", "zed"),
            ("PAGER", ""),
            ("GIT_PAGER", "cat"),
        ])
        .unwrap()
        .id,
        AgentId::ClaudeCode
    );
    // Devin > Instinct > Today > GeminiTasks
    assert_eq!(
        captured_env(&[
            ("DEVIN_DIR", "/home/devin"),
            ("INSTINCT_OUTER_TOOL_USE_ID", "tu-1"),
        ])
        .unwrap()
        .id,
        AgentId::Devin
    );
    assert_eq!(
        captured_env(&[
            ("TODAY_ENV", "production"),
            ("GEMINI_WORKSPACE_DIR", "/tmp/ws"),
        ])
        .unwrap()
        .id,
        AgentId::Today
    );
}

#[test]
fn new_agent_negative_controls_do_not_false_positive() {
    // Partial Grok Bot cloud combo (missing CURSOR_AGENT or second SAND_* var)
    assert!(
        captured_env(&[("SAND_MANIFEST_V2", "1"), ("SAND_SUPERVISOR_ENABLED", "1"),]).is_none()
    );
    // Human Zed terminal without agent pager overrides
    assert!(captured_env(&[("TERM_PROGRAM", "zed"), ("ZED_TERM", "true")]).is_none());
    assert!(
        captured_env(&[
            ("TERM_PROGRAM", "zed"),
            ("PAGER", "less"),
            ("GIT_PAGER", "cat"),
        ])
        .is_none()
    );
    // Partial Jules VM vars
    assert!(captured_env(&[("HOME", "/home/jules")]).is_none());
    assert!(captured_env(&[("USER", "swebot")]).is_none());
    // Wrong case on Aider's OR_APP_NAME
    assert!(captured_env(&[("OR_APP_NAME", "aider")]).is_none());
    // Excluded generic/config vars from Tier 2/3 research
    for (var, val) in [
        ("JARVIS_SESSION_ID", "generic-session"),
        ("QODER_SESSION_ID", "startup-config"),
        ("QWENWORK_BASE_URL", "https://example.test"),
        ("EXEC_FROM", "script"),
        ("CODEIUM_EDITOR_APP_ROOT", "/opt/windsurf"),
    ] {
        assert!(captured_env(&[(var, val)]).is_none(), "{var}");
    }
}

#[test]
fn oss_declaration_only_harnesses_classify_via_generic_vars() {
    for (slug, expected) in [
        ("sandbase-harness", AgentId::SandBaseHarness),
        ("claw-code", AgentId::ClawCode),
        ("reasonix", AgentId::Reasonix),
        ("deepagents", AgentId::DeepAgents),
        ("prime-agent", AgentId::PrimeAgent),
        ("jcode", AgentId::Jcode),
        ("codebuff", AgentId::Codebuff),
        ("hi", AgentId::Hi),
        ("nanobot", AgentId::Nanobot),
        ("zeroclaw", AgentId::ZeroClaw),
        ("nanoclaw", AgentId::NanoClaw),
        ("picoclaw", AgentId::PicoClaw),
        ("ironclaw", AgentId::IronClaw),
        ("pax", AgentId::Pax),
    ] {
        let agent = captured_env(&[("AI_AGENT", slug)]).unwrap();
        assert_eq!(agent.id, expected, "slug={slug}");
        assert_eq!(agent.id.as_str(), slug);
    }
}
