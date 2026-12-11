#nullable enable

using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Encodings.Web;
using System.Text.Json;
using IsAiAgent;

namespace IsAiAgent.Conformance
{
    internal static class Program
    {
        public static int Main()
        {
            string input = Console.In.ReadToEnd();
            using JsonDocument doc = JsonDocument.Parse(input);
            JsonElement root = doc.RootElement;

            bool listAgents = root.TryGetProperty("list_agents", out JsonElement listProp)
                && listProp.ValueKind == JsonValueKind.True;

            using var stdout = Console.OpenStandardOutput();
            var writerOptions = new JsonWriterOptions
            {
                Indented = false,
                Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            };

            using (var writer = new Utf8JsonWriter(stdout, writerOptions))
            {
                writer.WriteStartObject();

                writer.WritePropertyName("agents");
                writer.WriteStartArray();
                if (listAgents)
                {
                    IReadOnlyList<AgentId> allAgents = AgentIds.All;
                    for (int i = 0; i < allAgents.Count; i++)
                    {
                        AgentId id = allAgents[i];
                        writer.WriteStartObject();
                        writer.WriteString("id", id.ToSlug());
                        writer.WriteString("name", id.GetDisplayName());
                        writer.WritePropertyName("aliases");
                        writer.WriteStartArray();
                        IReadOnlyList<string> aliases = id.GetAliases();
                        for (int j = 0; j < aliases.Count; j++)
                        {
                            writer.WriteStringValue(aliases[j]);
                        }
                        writer.WriteEndArray();
                        writer.WriteBoolean("has_session_id", id.HasSessionIdSupport());
                        writer.WriteEndObject();
                    }
                }
                writer.WriteEndArray();

                writer.WritePropertyName("results");
                writer.WriteStartArray();
                if (root.TryGetProperty("cases", out JsonElement casesProp)
                    && casesProp.ValueKind == JsonValueKind.Array)
                {
                    foreach (JsonElement testCase in casesProp.EnumerateArray())
                    {
                        RunCase(writer, testCase);
                    }
                }
                writer.WriteEndArray();

                writer.WriteEndObject();
                writer.Flush();
            }

            stdout.WriteByte((byte)'\n');
            stdout.Flush();
            return 0;
        }

        private static void RunCase(Utf8JsonWriter writer, JsonElement testCase)
        {
            string id = testCase.GetProperty("id").GetString()
                ?? throw new InvalidOperationException("Missing case.id");
            string kind = testCase.GetProperty("kind").GetString()
                ?? throw new InvalidOperationException("Missing case.kind");

            switch (kind)
            {
                case "explain":
                    RunExplainCase(writer, id, testCase);
                    break;
                case "parse_agent_id":
                    RunParseAgentIdCase(writer, id, testCase);
                    break;
                case "from_generic_env":
                    RunFromGenericEnvCase(writer, id, testCase);
                    break;
                case "scrub_env":
                    RunScrubEnvCase(writer, id, testCase);
                    break;
                default:
                    throw new InvalidOperationException($"Unknown conformance case kind: {kind}");
            }
        }

        private static void RunExplainCase(Utf8JsonWriter writer, string id, JsonElement testCase)
        {
            Dictionary<string, string> env = ReadEnvMap(testCase.GetProperty("env"));
            var files = new HashSet<string>(StringComparer.Ordinal);
            if (testCase.TryGetProperty("files", out JsonElement filesProp)
                && filesProp.ValueKind == JsonValueKind.Array)
            {
                foreach (JsonElement f in filesProp.EnumerateArray())
                {
                    string? path = f.GetString();
                    if (path is not null)
                    {
                        files.Add(path);
                    }
                }
            }

            Detector detector = Detector.FromEnv(env).WithFileExists(p => files.Contains(p));
            bool isAiAgent = detector.IsAiAgent();
            Agent? detected = detector.Detect();
            IReadOnlyList<Agent> all = detector.DetectAll();
            DetectionReport report = detector.Explain();

            writer.WriteStartObject();
            writer.WriteString("id", id);
            writer.WriteBoolean("is_ai_agent", isAiAgent);

            writer.WritePropertyName("detect");
            WriteOptionalAgent(writer, detected);

            writer.WritePropertyName("detect_all");
            writer.WriteStartArray();
            for (int i = 0; i < all.Count; i++)
            {
                WriteAgent(writer, all[i]);
            }
            writer.WriteEndArray();

            writer.WritePropertyName("explain");
            WriteReport(writer, report);

            writer.WriteEndObject();
        }

        private static void RunParseAgentIdCase(Utf8JsonWriter writer, string id, JsonElement testCase)
        {
            string input = testCase.GetProperty("input").GetString()
                ?? throw new InvalidOperationException("Missing case.input");

            writer.WriteStartObject();
            writer.WriteString("id", id);
            if (AgentIds.TryParse(input, out AgentId agentId))
            {
                writer.WriteBoolean("ok", true);
                writer.WriteString("agent_id", agentId.ToSlug());
            }
            else
            {
                writer.WriteBoolean("ok", false);
                writer.WriteNull("agent_id");
            }
            writer.WriteEndObject();
        }

        private static void RunFromGenericEnvCase(Utf8JsonWriter writer, string id, JsonElement testCase)
        {
            string input = testCase.GetProperty("input").GetString()
                ?? throw new InvalidOperationException("Missing case.input");

            AgentId? agentId = AgentIds.FromGenericEnv(input);
            writer.WriteStartObject();
            writer.WriteString("id", id);
            if (agentId.HasValue)
            {
                writer.WriteString("agent_id", agentId.Value.ToSlug());
            }
            else
            {
                writer.WriteNull("agent_id");
            }
            writer.WriteEndObject();
        }

        private static void RunScrubEnvCase(Utf8JsonWriter writer, string id, JsonElement testCase)
        {
            Dictionary<string, string> env = ReadEnvMap(testCase.GetProperty("env"));
            Dictionary<string, string> output;

            if (testCase.TryGetProperty("impersonate", out JsonElement impProp)
                && impProp.ValueKind != JsonValueKind.Null)
            {
                string slug = impProp.GetString()
                    ?? throw new InvalidOperationException("Invalid impersonate slug");
                AgentId target = AgentIds.Parse(slug);
                output = AgentDetector.ImpersonateEnv(target, env);
            }
            else
            {
                output = AgentDetector.ScrubEnv(env);
            }

            var sorted = new SortedDictionary<string, string>(output, StringComparer.Ordinal);
            writer.WriteStartObject();
            writer.WriteString("id", id);
            writer.WritePropertyName("env");
            writer.WriteStartObject();
            foreach (KeyValuePair<string, string> pair in sorted)
            {
                writer.WriteString(pair.Key, pair.Value);
            }
            writer.WriteEndObject();
            writer.WriteEndObject();
        }

        private static Dictionary<string, string> ReadEnvMap(JsonElement element)
        {
            var map = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (JsonProperty prop in element.EnumerateObject())
            {
                map[prop.Name] = prop.Value.GetString()
                    ?? throw new InvalidOperationException($"Null env value for key '{prop.Name}'");
            }
            return map;
        }

        private static void WriteOptionalAgent(Utf8JsonWriter writer, Agent? agent)
        {
            if (agent is null)
            {
                writer.WriteNullValue();
            }
            else
            {
                WriteAgent(writer, agent);
            }
        }

        private static void WriteAgent(Utf8JsonWriter writer, Agent agent)
        {
            writer.WriteStartObject();
            writer.WriteString("id", agent.Id.ToSlug());
            writer.WriteString("name", agent.Name);
            writer.WriteBoolean("is_known", agent.IsKnown);

            writer.WritePropertyName("signal");
            WriteSignal(writer, agent.Signal);

            WriteOptionalString(writer, "session_id", agent.SessionId);
            WriteOptionalString(writer, "scoped_session_id", agent.ScopedSessionId);
            WriteOptionalString(writer, "traceparent", agent.Traceparent);
            WriteOptionalString(writer, "trace_id", agent.TraceId);
            WriteOptionalString(writer, "parent_id", agent.ParentId);

            if (agent.TraceSampled.HasValue)
            {
                writer.WriteBoolean("trace_sampled", agent.TraceSampled.Value);
            }
            else
            {
                writer.WriteNull("trace_sampled");
            }

            writer.WriteEndObject();
        }

        private static void WriteSignal(Utf8JsonWriter writer, Signal signal)
        {
            writer.WriteStartObject();
            if (signal is EnvVarSignal env)
            {
                writer.WriteString("type", "env");
                writer.WriteString("name", env.Name);
                writer.WriteString("value", env.Value);
            }
            else if (signal is FileSignal file)
            {
                writer.WriteString("type", "file");
                writer.WriteString("path", file.Path);
            }
            else
            {
                writer.WriteString("type", "unknown");
            }
            writer.WriteEndObject();
        }

        private static void WriteReport(Utf8JsonWriter writer, DetectionReport report)
        {
            writer.WriteStartObject();

            writer.WritePropertyName("primary");
            WriteOptionalAgent(writer, report.Primary);

            writer.WritePropertyName("matches");
            writer.WriteStartArray();
            for (int i = 0; i < report.Matches.Count; i++)
            {
                WriteAgent(writer, report.Matches[i]);
            }
            writer.WriteEndArray();

            writer.WritePropertyName("signals");
            writer.WriteStartArray();
            for (int i = 0; i < report.Signals.Count; i++)
            {
                MatchedSignal ms = report.Signals[i];
                writer.WriteStartObject();
                writer.WriteString("agent", ms.Agent.ToSlug());
                writer.WriteString("kind", ms.Kind.ToWireName());
                writer.WritePropertyName("signal");
                WriteSignal(writer, ms.Signal);
                writer.WriteEndObject();
            }
            writer.WriteEndArray();

            writer.WritePropertyName("ignored");
            writer.WriteStartArray();
            for (int i = 0; i < report.Ignored.Count; i++)
            {
                IgnoredSignal ig = report.Ignored[i];
                writer.WriteStartObject();
                writer.WriteString("name", ig.Name);
                writer.WriteString("value", ig.Value);
                writer.WriteString("reason", ig.Reason);
                writer.WriteEndObject();
            }
            writer.WriteEndArray();

            writer.WriteEndObject();
        }

        private static void WriteOptionalString(Utf8JsonWriter writer, string name, string? value)
        {
            if (value is null)
            {
                writer.WriteNull(name);
            }
            else
            {
                writer.WriteString(name, value);
            }
        }
    }
}
