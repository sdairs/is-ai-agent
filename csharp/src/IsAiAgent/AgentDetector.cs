#nullable enable

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;

namespace IsAiAgent
{
    /// <summary>
    /// Static entry points for detecting AI coding agents and scrubbing or impersonating
    /// agent environment markers for subprocesses.
    /// </summary>
    public static class AgentDetector
    {
        /// <summary>
        /// Returns <see langword="true"/> if any AI agent signal is present in the current process.
        /// </summary>
        /// <returns><see langword="true"/> when running under a detected AI agent; otherwise <see langword="false"/>.</returns>
        public static bool IsAiAgent() => Detector.Process().IsAiAgent();

        /// <summary>
        /// Detects the primary AI agent for the current process, if any.
        /// </summary>
        /// <returns>The detected <see cref="Agent"/>, or <see langword="null"/> if none was detected.</returns>
        public static Agent? Detect() => Detector.Process().Detect();

        /// <summary>
        /// Detects all distinct AI agents present in the current process, in priority order.
        /// </summary>
        /// <returns>A read-only list of detected agents.</returns>
        public static IReadOnlyList<Agent> DetectAll() => Detector.Process().DetectAll();

        /// <summary>
        /// Runs full diagnostic detection on the current process.
        /// </summary>
        /// <returns>A <see cref="DetectionReport"/> containing matches, signals, and ignored variables.</returns>
        public static DetectionReport Explain() => Detector.Process().Explain();

        /// <summary>
        /// Returns all environment variable names consulted during detection (including generic variables,
        /// tool rules, session IDs, and <c>TRACEPARENT</c>).
        /// </summary>
        /// <returns>A read-only list of environment variable names in canonical specification order.</returns>
        public static IReadOnlyList<string> DetectionEnvVars() => GeneratedRules.DetectionEnvVars;

        /// <summary>
        /// Returns a copy of <paramref name="env"/> (or the current process environment when <see langword="null"/>)
        /// with AI agent detection and session environment variables removed while preserving standard shell
        /// variables (<c>PATH</c>, <c>HOME</c>, <c>USER</c>, etc.).
        /// </summary>
        /// <param name="env">Optional environment dictionary to scrub; defaults to the current process environment.</param>
        /// <returns>A new scrubbed environment dictionary.</returns>
        public static Dictionary<string, string> ScrubEnv(IReadOnlyDictionary<string, string>? env = null)
        {
            IReadOnlyDictionary<string, string> source = env ?? CaptureProcessEnv();
            var result = new Dictionary<string, string>(source.Count, StringComparer.Ordinal);
            foreach (KeyValuePair<string, string> pair in source)
            {
                result[pair.Key] = pair.Value;
            }

            IReadOnlyList<string> detectionVars = GeneratedRules.DetectionEnvVars;
            for (int i = 0; i < detectionVars.Count; i++)
            {
                string varName = detectionVars[i];
                if (!GeneratedRules.SharedAmbientVars.Contains(varName))
                {
                    result.Remove(varName);
                }
            }

            Func<string, string?> lookup = name => source.TryGetValue(name, out string? value) ? value : null;
            var conditionalRemovals = GeneratedRules.ScrubConditionalRemovals;
            for (int i = 0; i < conditionalRemovals.Length; i++)
            {
                var (varName, predicate) = conditionalRemovals[i];
                if (predicate.Matches(lookup))
                {
                    result.Remove(varName);
                }
            }

            return result;
        }

        /// <summary>
        /// Scrubs inherited AI agent markers from <paramref name="env"/> (via <see cref="ScrubEnv"/>) and sets
        /// <c>AI_AGENT</c> to <paramref name="id"/>'s canonical slug so a child or simulated environment sees
        /// a clean, deterministic agent identity.
        /// </summary>
        /// <param name="id">The agent identity to impersonate.</param>
        /// <param name="env">Optional environment dictionary to scrub; defaults to the current process environment.</param>
        /// <returns>A new scrubbed environment dictionary with <c>AI_AGENT</c> set.</returns>
        public static Dictionary<string, string> ImpersonateEnv(
            AgentId id,
            IReadOnlyDictionary<string, string>? env = null)
        {
            Dictionary<string, string> result = ScrubEnv(env);
            result[GeneratedRules.GenericVars[0]] = id.ToSlug();
            return result;
        }

        /// <summary>
        /// Removes AI agent detection and session environment variables from <paramref name="psi"/>'s
        /// <see cref="ProcessStartInfo.Environment"/> while preserving standard shell variables.
        /// </summary>
        /// <param name="psi">The <see cref="ProcessStartInfo"/> to scrub.</param>
        /// <returns>The same <paramref name="psi"/> instance for fluent chaining.</returns>
        public static ProcessStartInfo Scrub(ProcessStartInfo psi)
        {
            if (psi is null)
            {
                throw new ArgumentNullException(nameof(psi));
            }

            var env = psi.Environment;
            Func<string, string?> lookup = name => env.TryGetValue(name, out var value) ? value : null;

            // Evaluate conditional removals before stripping unconditional variables so
            // compound predicates see the pre-scrub environment.
            var conditionalRemovals = GeneratedRules.ScrubConditionalRemovals;
            var toRemoveConditionally = new List<string>();
            for (int i = 0; i < conditionalRemovals.Length; i++)
            {
                var (varName, predicate) = conditionalRemovals[i];
                if (predicate.Matches(lookup))
                {
                    toRemoveConditionally.Add(varName);
                }
            }

            IReadOnlyList<string> detectionVars = GeneratedRules.DetectionEnvVars;
            for (int i = 0; i < detectionVars.Count; i++)
            {
                string varName = detectionVars[i];
                if (!GeneratedRules.SharedAmbientVars.Contains(varName))
                {
                    env.Remove(varName);
                }
            }

            for (int i = 0; i < toRemoveConditionally.Count; i++)
            {
                env.Remove(toRemoveConditionally[i]);
            }

            return psi;
        }

        /// <summary>
        /// Scrubs inherited AI agent markers from <paramref name="psi"/> (via <see cref="Scrub"/>) and sets
        /// <c>AI_AGENT</c> to <paramref name="id"/>'s canonical slug.
        /// </summary>
        /// <param name="psi">The <see cref="ProcessStartInfo"/> to configure.</param>
        /// <param name="id">The agent identity to impersonate.</param>
        /// <returns>The same <paramref name="psi"/> instance for fluent chaining.</returns>
        public static ProcessStartInfo Impersonate(ProcessStartInfo psi, AgentId id)
        {
            Scrub(psi);
            psi.Environment[GeneratedRules.GenericVars[0]] = id.ToSlug();
            return psi;
        }

        private static Dictionary<string, string> CaptureProcessEnv()
        {
            var map = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (DictionaryEntry entry in Environment.GetEnvironmentVariables())
            {
                if (entry.Key is string key && entry.Value is string value)
                {
                    map[key] = value;
                }
            }

            return map;
        }
    }
}
