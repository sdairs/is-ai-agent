# IsAiAgent (.NET)

Zero-dependency .NET library (`netstandard2.1` and `net8.0`, NativeAOT-compatible) to detect whether the current process is being invoked by an AI coding agent and identify which one.

Part of the [`is-ai-agent`](https://github.com/sdairs/is-ai-agent) monorepo — generated from the shared `spec/rules.json` specification and verified against the full cross-language conformance suite.

## Installation

```bash
dotnet add package IsAiAgent
```

## Quick Start

```csharp
using System;
using IsAiAgent;

if (AgentDetector.IsAiAgent())
{
    Console.WriteLine("Running inside an AI coding agent");
}

Agent? agent = AgentDetector.Detect();
if (agent is not null)
{
    Console.WriteLine($"Agent: {agent.Name} ({agent.Id.ToSlug()}) via {agent.Signal}");
    if (agent.ScopedSessionId is not null)
    {
        Console.WriteLine($"Session: {agent.ScopedSessionId}");
    }
}
```

## Custom Environments & Diagnostics

```csharp
using System.Collections.Generic;
using IsAiAgent;

var env = new Dictionary<string, string>
{
    ["CLAUDECODE"] = "1",
    ["CLAUDE_CODE_SESSION_ID"] = "sess-123",
    ["TRACEPARENT"] = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
};

DetectionReport report = Detector.FromEnv(env).Explain();
Console.WriteLine(report.Primary?.Name);      // "Claude Code"
Console.WriteLine(report.Primary?.TraceId);   // "0af7651916cd43dd8448eb211c80319c"
Console.WriteLine(report.Signals.Count);      // 1
```

## Scrubbing & Impersonating Subprocesses

```csharp
using System.Diagnostics;
using IsAiAgent;

var psi = new ProcessStartInfo("my-cli", "--check")
{
    UseShellExecute = false,
};

// Strip inherited agent markers for deterministic CLI tests
AgentDetector.Scrub(psi);

// Or scrub and present a specific agent identity
AgentDetector.Impersonate(psi, AgentId.ClaudeCode);
```

## Building & Testing

```bash
dotnet build csharp/IsAiAgent.sln -c Release
dotnet run --project csharp/tests/IsAiAgent.Tests -c Release
```

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
