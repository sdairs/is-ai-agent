//! Demonstrates how a CLI can branch its output based on the agent.
//!
//! Run with: `cargo run --example detect`
//! Or:       `AGENT=goose cargo run --example detect`
//! Or:       `DSH_SHELL=1 DSH_SESSION_ID=demo cargo run --example detect`
//!
//! Inherited markers attribute a process to a harness; they do not prove that
//! a model requested this command. No match does not prove a human caller.

use is_ai_agent::detect;

fn main() {
    match detect() {
        Some(agent) => {
            println!("agent: {} ({}) via {}", agent.name, agent.id, agent.signal);
            // Correlate using both the harness identity and its opaque id.
            // Codex returns a thread id, never its shared root-session id.
            match agent.scoped_session_id() {
                Some(scoped) => println!("session: {scoped}"),
                None => println!("session: <none available>"),
            }
            if let Some(trace_id) = agent.trace_id() {
                println!("trace: {trace_id}");
            }
            println!(r#"{{"error":"config_missing","suggestion":"run ./setup.sh"}}"#);
        }
        None => {
            println!("no AI agent detected");
            println!("Error: Config file not found. Run ./setup.sh to initialize.");
        }
    }
}
