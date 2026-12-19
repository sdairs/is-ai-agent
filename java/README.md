# is-ai-agent (Java 17)

Zero-dependency Java 17 library to detect whether the current process is being invoked by an AI coding agent, and identify which one.

## Installation

### Maven

```xml
<dependency>
    <groupId>io.github.sdairs</groupId>
    <artifactId>is-ai-agent</artifactId>
    <version>0.10.0</version>
</dependency>
```

### Gradle

```kotlin
implementation("io.github.sdairs:is-ai-agent:0.10.0")
```

## Quick Start

```java
import io.github.sdairs.isaiagent.Agent;
import io.github.sdairs.isaiagent.AgentId;
import io.github.sdairs.isaiagent.DetectionReport;
import io.github.sdairs.isaiagent.Detector;
import io.github.sdairs.isaiagent.IsAiAgent;
import java.util.Map;
import java.util.Optional;

// Fast boolean check against the live process
if (IsAiAgent.isAiAgent()) {
    System.out.println("Running inside an AI coding agent");
}

// Identify the primary agent, session ID, and W3C trace context
Optional<Agent> agent = IsAiAgent.detect();
agent.ifPresent(a -> {
    System.out.println("Agent: " + a.name() + " (" + a.id().slug() + ")");
    System.out.println("Signal: " + a.signal().describe());
    a.scopedSessionId().ifPresent(s -> System.out.println("Session: " + s));
    a.traceId().ifPresent(t -> System.out.println("Trace ID: " + t));
});

// Full diagnostics (all nested agents, signals, and ignored near-misses)
DetectionReport report = IsAiAgent.explain();

// Inspect a captured environment map (filesystem checks disabled by default)
Optional<Agent> simulated = Detector.fromEnv(Map.of("CLAUDECODE", "1")).detect();

// Scrub or impersonate child process environments
ProcessBuilder pb = new ProcessBuilder("my-cli", "--version");
IsAiAgent.scrub(pb);
// Or pin a deterministic agent identity:
IsAiAgent.impersonate(pb, AgentId.CLAUDE_CODE);
```

## Building and Testing

From the `java/` directory:

```bash
mvn test
```

Code generation for `AgentId.java` and `GeneratedRules.java` is driven from `spec/rules.json`:

```bash
python3 scripts/generate.py --target java
```

## License

Dual-licensed under MIT or Apache-2.0.
