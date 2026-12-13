#nullable enable

using System;

namespace IsAiAgent
{
    /// <summary>
    /// A detected AI coding agent and the signal that revealed it.
    /// </summary>
    public sealed class Agent : IEquatable<Agent>
    {
        /// <summary>
        /// Initializes a new <see cref="Agent"/> instance.
        /// </summary>
        /// <param name="id">Canonical identifier for the detected agent.</param>
        /// <param name="name">Human-readable display name for the detected agent.</param>
        /// <param name="signal">The primary environment variable or filesystem signal that triggered detection.</param>
        /// <param name="sessionId">Optional opaque correlation ID exposed by the harness.</param>
        /// <param name="traceparent">Optional raw W3C Trace Context <c>TRACEPARENT</c> value from the environment.</param>
        public Agent(
            AgentId id,
            string name,
            Signal signal,
            string? sessionId = null,
            string? traceparent = null)
        {
            Id = id;
            Name = name ?? throw new ArgumentNullException(nameof(name));
            Signal = signal ?? throw new ArgumentNullException(nameof(signal));
            SessionId = sessionId;
            Traceparent = traceparent;
        }

        /// <summary>Gets the canonical identifier for the detected agent.</summary>
        public AgentId Id { get; }

        /// <summary>Gets the human-readable display name for the detected agent (for example <c>"Claude Code"</c>).</summary>
        public string Name { get; }

        /// <summary>Gets the primary environment variable or filesystem signal that triggered detection.</summary>
        public Signal Signal { get; }

        /// <summary>
        /// Gets the opaque correlation ID for the detected harness, or <see langword="null"/> when no
        /// supported source is present.
        /// </summary>
        public string? SessionId { get; }

        /// <summary>
        /// Gets the raw W3C Trace Context <c>TRACEPARENT</c> value from the environment, or
        /// <see langword="null"/> when absent or blank.
        /// </summary>
        public string? Traceparent { get; }

        /// <summary>
        /// Gets a value indicating whether this agent has a specific known identity (that is, not <see cref="AgentId.Unknown"/>).
        /// </summary>
        public bool IsKnown => Id.IsKnown();

        /// <summary>
        /// Returns <see langword="true"/> if this agent's <see cref="Id"/> matches <paramref name="id"/>.
        /// </summary>
        /// <param name="id">The identifier to compare against.</param>
        /// <returns><see langword="true"/> when equal; otherwise <see langword="false"/>.</returns>
        public bool Is(AgentId id) => Id == id;

        /// <summary>
        /// Gets the session ID namespaced with the canonical agent slug (<c>"&lt;slug&gt;:&lt;session_id&gt;"</c>),
        /// or <see langword="null"/> when <see cref="SessionId"/> is <see langword="null"/>.
        /// </summary>
        public string? ScopedSessionId =>
            SessionId is not null ? $"{Id.ToSlug()}:{SessionId}" : null;

        /// <summary>
        /// Gets the 32-hex-digit trace-id extracted from <see cref="Traceparent"/>, or <see langword="null"/>
        /// when <see cref="Traceparent"/> is absent or not a well-formed W3C value.
        /// </summary>
        public string? TraceId =>
            Traceparent is not null && InternalHelpers.TryParseTraceparent(Traceparent, out var parsed)
                ? parsed.TraceId
                : null;

        /// <summary>
        /// Gets the 16-hex-digit parent-id (span-id) extracted from <see cref="Traceparent"/>, or
        /// <see langword="null"/> when <see cref="Traceparent"/> is absent or not a well-formed W3C value.
        /// </summary>
        public string? ParentId =>
            Traceparent is not null && InternalHelpers.TryParseTraceparent(Traceparent, out var parsed)
                ? parsed.ParentId
                : null;

        /// <summary>
        /// Gets whether the W3C Trace Context <c>sampled</c> flag (bit 0 of <c>trace-flags</c>) is set in
        /// <see cref="Traceparent"/>, or <see langword="null"/> when no valid <see cref="Traceparent"/> is present.
        /// </summary>
        public bool? TraceSampled =>
            Traceparent is not null && InternalHelpers.TryParseTraceparent(Traceparent, out var parsed)
                ? (parsed.Flags & 0x01) != 0
                : (bool?)null;

        /// <inheritdoc />
        public bool Equals(Agent? other)
        {
            if (other is null)
            {
                return false;
            }

            if (ReferenceEquals(this, other))
            {
                return true;
            }

            return Id == other.Id
                && string.Equals(Name, other.Name, StringComparison.Ordinal)
                && Signal.Equals(other.Signal)
                && string.Equals(SessionId, other.SessionId, StringComparison.Ordinal)
                && string.Equals(Traceparent, other.Traceparent, StringComparison.Ordinal);
        }

        /// <inheritdoc />
        public override bool Equals(object? obj) => obj is Agent other && Equals(other);

        /// <inheritdoc />
        public override int GetHashCode() =>
            HashCode.Combine(
                Id,
                StringComparer.Ordinal.GetHashCode(Name),
                Signal.GetHashCode(),
                SessionId is not null ? StringComparer.Ordinal.GetHashCode(SessionId) : 0,
                Traceparent is not null ? StringComparer.Ordinal.GetHashCode(Traceparent) : 0);

        /// <inheritdoc />
        public override string ToString() => $"{Name} ({Id.ToSlug()}, {Signal})";

        /// <summary>Determines whether two <see cref="Agent"/> instances are equal.</summary>
        public static bool operator ==(Agent? left, Agent? right) => Equals(left, right);

        /// <summary>Determines whether two <see cref="Agent"/> instances are not equal.</summary>
        public static bool operator !=(Agent? left, Agent? right) => !Equals(left, right);
    }
}
