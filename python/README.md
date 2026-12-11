# is-ai-agent (Python)

Detect whether the current process is being invoked by an AI coding agent, and identify which one.

- **Zero runtime dependencies** (pure Python 3.9+ standard library)
- **Fully typed** (PEP 561 `py.typed`)
- **Identical detection rules** generated from the shared [`spec/rules.json`](https://github.com/sdairs/is-ai-agent/blob/main/spec/rules.json) across 79 known agents

## Installation

```bash
pip install is-ai-agent
```

## Quick start

```python
import is_ai_agent

if is_ai_agent.is_ai_agent():
    # emit machine-friendly output
    ...

agent = is_ai_agent.detect()
if agent is not None:
    print(f"Running under {agent.name} ({agent.id.slug}) via {agent.signal}")
    if agent.session_id:
        print(f"Session: {agent.scoped_session_id()}")
```

## Testing & custom environments

Use `Detector.from_env()` to inspect a captured environment without touching the live process or filesystem:

```python
from is_ai_agent import AgentId, Detector, impersonate_env, scrub_env

detector = Detector.from_env({"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "sess-1"})
agent = detector.detect()
assert agent is not None and agent.is_agent(AgentId.CLAUDE_CODE)

# Full diagnostic report (primary, nested matches, matched signals, near-misses)
report = detector.explain()

# Scrub or impersonate environments for subprocesses
clean_env = scrub_env()
sim_env = impersonate_env(AgentId.CODEX, clean_env)
```

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
