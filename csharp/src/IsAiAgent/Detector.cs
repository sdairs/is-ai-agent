#nullable enable

using System;
using System.Collections.Generic;
using System.IO;

namespace IsAiAgent
{
    /// <summary>
    /// Configurable detector for inspecting the live process, captured environment dictionaries,
    /// custom lookup delegates, or sandboxed environments without filesystem access.
    /// </summary>
    public sealed class Detector
    {
        private static readonly Func<string, bool> DisabledFileExists = _ => false;
        private static readonly Func<string, bool> LiveFileExists = path => File.Exists(path) || Directory.Exists(path);

        private readonly Func<string, string?> _env;
        private readonly Func<string, bool> _fileExists;

        private Detector(Func<string, string?> env, Func<string, bool> fileExists)
        {
            _env = env;
            _fileExists = fileExists;
        }

        /// <summary>
        /// Creates a detector inspecting the live process environment and filesystem.
        /// </summary>
        /// <returns>A new <see cref="Detector"/> targeting the current process.</returns>
        public static Detector Process() =>
            new Detector(Environment.GetEnvironmentVariable, LiveFileExists);

        /// <summary>
        /// Creates a detector backed by <paramref name="env"/> with filesystem checks disabled.
        /// </summary>
        /// <param name="env">Environment variable dictionary to inspect.</param>
        /// <returns>A new <see cref="Detector"/>.</returns>
        public static Detector FromEnv(IReadOnlyDictionary<string, string> env)
        {
            if (env is null)
            {
                throw new ArgumentNullException(nameof(env));
            }

            return new Detector(
                name => env.TryGetValue(name, out string? value) ? value : null,
                DisabledFileExists);
        }

        /// <summary>
        /// Creates a detector backed by an environment variable lookup delegate with filesystem checks disabled.
        /// </summary>
        /// <param name="lookup">Function returning the value for an environment variable name, or <see langword="null"/> if unset.</param>
        /// <returns>A new <see cref="Detector"/>.</returns>
        public static Detector FromEnv(Func<string, string?> lookup)
        {
            if (lookup is null)
            {
                throw new ArgumentNullException(nameof(lookup));
            }

            return new Detector(lookup, DisabledFileExists);
        }

        /// <summary>
        /// Returns a new <see cref="Detector"/> with all filesystem marker checks disabled.
        /// </summary>
        /// <returns>A detector with filesystem checks disabled.</returns>
        public Detector NoFilesystem() => new Detector(_env, DisabledFileExists);

        /// <summary>
        /// Returns a new <see cref="Detector"/> with the specified filesystem existence predicate.
        /// </summary>
        /// <param name="fileExists">Predicate returning <see langword="true"/> when a marker path exists.</param>
        /// <returns>A detector using <paramref name="fileExists"/>.</returns>
        public Detector WithFileExists(Func<string, bool> fileExists)
        {
            if (fileExists is null)
            {
                throw new ArgumentNullException(nameof(fileExists));
            }

            return new Detector(_env, fileExists);
        }

        /// <summary>
        /// Returns <see langword="true"/> if any AI agent signal is present.
        /// </summary>
        /// <returns><see langword="true"/> when an AI agent signal is detected; otherwise <see langword="false"/>.</returns>
        public bool IsAiAgent()
        {
            string[] genericVars = GeneratedRules.GenericVars;
            for (int i = 0; i < genericVars.Length; i++)
            {
                string varName = genericVars[i];
                string? value = InternalHelpers.GenericValue(_env(varName));
                if (value is not null)
                {
                    AgentId id = InternalHelpers.ClassifyGenericValue(value);
                    if (id.IsKnown()
                        || string.Equals(varName, "AI_AGENT", StringComparison.Ordinal)
                        || InternalHelpers.IsTruthy(value))
                    {
                        return true;
                    }
                }
            }

            var rules = GeneratedRules.Rules;
            for (int i = 0; i < rules.Length; i++)
            {
                if (rules[i].Predicate.Matches(_env))
                {
                    return true;
                }
            }

            var fileSignals = GeneratedRules.FileSignals;
            for (int i = 0; i < fileSignals.Length; i++)
            {
                if (_fileExists(fileSignals[i].Path))
                {
                    return true;
                }
            }

            return false;
        }

        /// <summary>
        /// Detects the primary AI agent, if any.
        /// </summary>
        /// <returns>The detected <see cref="Agent"/>, or <see langword="null"/> if none was detected.</returns>
        public Agent? Detect()
        {
            Agent? genericFallback = null;
            string[] genericVars = GeneratedRules.GenericVars;
            for (int i = 0; i < genericVars.Length; i++)
            {
                string varName = genericVars[i];
                string? value = InternalHelpers.GenericValue(_env(varName));
                if (value is not null)
                {
                    AgentId id = InternalHelpers.ClassifyGenericValue(value);
                    if (!id.IsKnown()
                        && string.Equals(varName, "AGENT", StringComparison.Ordinal)
                        && !InternalHelpers.IsTruthy(value))
                    {
                        continue;
                    }

                    Agent agent = BuildAgent(id, new EnvVarSignal(varName, value));
                    if (id.IsKnown())
                    {
                        return agent;
                    }

                    if (genericFallback is null)
                    {
                        genericFallback = agent;
                    }
                }
            }

            var rules = GeneratedRules.Rules;
            for (int i = 0; i < rules.Length; i++)
            {
                var (predicate, agentId) = rules[i];
                var matched = predicate.Read(_env);
                if (matched.HasValue)
                {
                    return BuildAgent(agentId, new EnvVarSignal(matched.Value.Name, matched.Value.Value));
                }
            }

            var fileSignals = GeneratedRules.FileSignals;
            for (int i = 0; i < fileSignals.Length; i++)
            {
                var (path, agentId) = fileSignals[i];
                if (_fileExists(path))
                {
                    return BuildAgent(agentId, new FileSignal(path));
                }
            }

            return genericFallback;
        }

        /// <summary>
        /// Detects all distinct AI agents present, in priority order.
        /// </summary>
        /// <returns>A read-only list of detected agents.</returns>
        public IReadOnlyList<Agent> DetectAll() => Explain().Matches;

        /// <summary>
        /// Runs full diagnostic detection, including secondary signals and ignored near-miss environment variables.
        /// </summary>
        /// <returns>A <see cref="DetectionReport"/> describing all matched and ignored signals.</returns>
        public DetectionReport Explain()
        {
            var matches = new List<Agent>();
            var signals = new List<MatchedSignal>();
            var ignored = new List<IgnoredSignal>();
            var fallbacks = new List<(Agent Agent, MatchedSignal Signal)>();

            void PushAgent(AgentId id, Signal signal, SignalKind kind)
            {
                var (refinedId, refinementSig) = RefineAgent(id);
                var refined = new Agent(
                    refinedId,
                    refinedId.GetDisplayName(),
                    signal,
                    SessionIdFor(refinedId),
                    InternalHelpers.Nonblank(_env(GeneratedRules.TraceparentVar)));

                signals.Add(new MatchedSignal(id, signal, kind));
                if (refinementSig.HasValue)
                {
                    signals.Add(new MatchedSignal(
                        refinedId,
                        new EnvVarSignal(refinementSig.Value.Name, refinementSig.Value.Value),
                        SignalKind.Refinement));
                }

                bool alreadyPresent = false;
                for (int i = 0; i < matches.Count; i++)
                {
                    if (matches[i].Id == refined.Id)
                    {
                        alreadyPresent = true;
                        break;
                    }
                }

                if (!alreadyPresent)
                {
                    matches.Add(refined);
                }
            }

            // 1. Generic AI_AGENT / AGENT
            string[] genericVars = GeneratedRules.GenericVars;
            for (int i = 0; i < genericVars.Length; i++)
            {
                string varName = genericVars[i];
                string? raw = _env(varName);
                if (raw is null)
                {
                    continue;
                }

                if (raw.Trim().Length == 0)
                {
                    ignored.Add(new IgnoredSignal(varName, raw, "blank generic value"));
                    continue;
                }

                if (InternalHelpers.IsFalsy(raw))
                {
                    ignored.Add(new IgnoredSignal(varName, raw, "explicitly falsy generic value"));
                    continue;
                }

                AgentId id = InternalHelpers.ClassifyGenericValue(raw);
                if (id.IsKnown())
                {
                    PushAgent(id, new EnvVarSignal(varName, raw), SignalKind.Generic);
                }
                else if (string.Equals(varName, "AGENT", StringComparison.Ordinal)
                    && !InternalHelpers.IsTruthy(raw))
                {
                    ignored.Add(new IgnoredSignal(varName, raw, "unrecognized legacy AGENT value"));
                }
                else
                {
                    var signal = new EnvVarSignal(varName, raw);
                    Agent agent = BuildAgent(AgentId.Unknown, signal);
                    fallbacks.Add((
                        agent,
                        new MatchedSignal(AgentId.Unknown, signal, SignalKind.GenericFallback)));
                }
            }

            // 2. Tool-specific declarative rules
            var rules = GeneratedRules.Rules;
            for (int i = 0; i < rules.Length; i++)
            {
                var (predicate, agentId) = rules[i];
                var matched = predicate.Read(_env);
                if (matched.HasValue)
                {
                    PushAgent(
                        agentId,
                        new EnvVarSignal(matched.Value.Name, matched.Value.Value),
                        SignalKind.ToolEnv);
                }
            }

            // 3. Filesystem markers
            var fileSignals = GeneratedRules.FileSignals;
            for (int i = 0; i < fileSignals.Length; i++)
            {
                var (path, agentId) = fileSignals[i];
                if (_fileExists(path))
                {
                    PushAgent(agentId, new FileSignal(path), SignalKind.File);
                }
            }

            // 4. Generic fallbacks (only become primary when no specific rule matched)
            for (int i = 0; i < fallbacks.Count; i++)
            {
                var (agent, sig) = fallbacks[i];
                signals.Add(sig);
                if (matches.Count == 0)
                {
                    matches.Add(agent);
                }
            }

            // 5. Near-miss diagnostics for guarded / compound rules
            var nearMisses = GeneratedRules.NearMisses;
            for (int i = 0; i < nearMisses.Length; i++)
            {
                var (when, unless, reason) = nearMisses[i];
                var matched = when.Read(_env);
                if (matched.HasValue && !unless.Matches(_env))
                {
                    ignored.Add(new IgnoredSignal(matched.Value.Name, matched.Value.Value, reason));
                }
            }

            Agent? primary = matches.Count > 0 ? matches[0] : null;
            return new DetectionReport(
                primary,
                matches.AsReadOnly(),
                signals.AsReadOnly(),
                ignored.AsReadOnly());
        }

        private (AgentId Id, (string Name, string Value)? RefinementSignal) RefineAgent(AgentId id)
        {
            var refinements = GeneratedRules.Refinements;
            for (int i = 0; i < refinements.Length; i++)
            {
                var (from, to, predicate) = refinements[i];
                if (id == from)
                {
                    var matched = predicate.Read(_env);
                    if (matched.HasValue)
                    {
                        return (to, matched);
                    }
                }
            }

            return (id, null);
        }

        private Agent BuildAgent(AgentId id, Signal signal)
        {
            var (refinedId, _) = RefineAgent(id);
            return new Agent(
                refinedId,
                refinedId.GetDisplayName(),
                signal,
                SessionIdFor(refinedId),
                InternalHelpers.Nonblank(_env(GeneratedRules.TraceparentVar)));
        }

        private string? SessionIdFor(AgentId id)
        {
            EnvPredicate[] rules = GeneratedRules.GetSessionRules(id);
            for (int i = 0; i < rules.Length; i++)
            {
                var matched = rules[i].Read(_env);
                if (matched.HasValue)
                {
                    return matched.Value.Value;
                }
            }

            return null;
        }
    }
}
