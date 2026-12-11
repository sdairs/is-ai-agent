#nullable enable

using System;

namespace IsAiAgent
{
    /// <summary>
    /// Classification of how a matched signal contributed to a <see cref="DetectionReport"/>.
    /// </summary>
    public enum SignalKind
    {
        /// <summary>Known agent identity asserted via <c>AI_AGENT</c> or <c>AGENT</c>.</summary>
        Generic,

        /// <summary>Refinement marker (for example <c>CLAUDE_CODE_IS_COWORK</c> refining <see cref="AgentId.ClaudeCode"/> to <see cref="AgentId.Cowork"/>).</summary>
        Refinement,

        /// <summary>Tool-specific environment variable or compound rule.</summary>
        ToolEnv,

        /// <summary>Filesystem marker check (for example <c>/opt/.devin</c>).</summary>
        File,

        /// <summary>Fallback generic signal (<c>AGENT=1</c>, <c>AI_AGENT=true</c>, or unknown <c>AI_AGENT</c> name).</summary>
        GenericFallback,
    }

    /// <summary>
    /// Extension helpers for <see cref="SignalKind"/>.
    /// </summary>
    public static class SignalKindExtensions
    {
        /// <summary>
        /// Returns the canonical snake_case wire name for this <see cref="SignalKind"/>.
        /// </summary>
        /// <param name="kind">The signal kind.</param>
        /// <returns>The wire name (<c>"generic"</c>, <c>"refinement"</c>, <c>"tool_env"</c>, <c>"file"</c>, or <c>"generic_fallback"</c>).</returns>
        public static string ToWireName(this SignalKind kind) => kind switch
        {
            SignalKind.Generic => "generic",
            SignalKind.Refinement => "refinement",
            SignalKind.ToolEnv => "tool_env",
            SignalKind.File => "file",
            SignalKind.GenericFallback => "generic_fallback",
            _ => throw new ArgumentOutOfRangeException(nameof(kind), kind, "Unknown SignalKind value."),
        };
    }
}
