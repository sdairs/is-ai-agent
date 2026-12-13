#nullable enable

using System;
using System.Collections.Generic;

namespace IsAiAgent
{
    /// <summary>
    /// A single matching signal captured during <see cref="Detector.Explain"/>.
    /// </summary>
    public sealed class MatchedSignal : IEquatable<MatchedSignal>
    {
        /// <summary>
        /// Initializes a new <see cref="MatchedSignal"/>.
        /// </summary>
        /// <param name="agent">The agent identified by this signal.</param>
        /// <param name="signal">The matched signal.</param>
        /// <param name="kind">The role of this signal in the detection precedence hierarchy.</param>
        public MatchedSignal(AgentId agent, Signal signal, SignalKind kind)
        {
            Agent = agent;
            Signal = signal ?? throw new ArgumentNullException(nameof(signal));
            Kind = kind;
        }

        /// <summary>Gets the agent identified by this signal.</summary>
        public AgentId Agent { get; }

        /// <summary>Gets the matched signal.</summary>
        public Signal Signal { get; }

        /// <summary>Gets the role of this signal in the detection precedence hierarchy.</summary>
        public SignalKind Kind { get; }

        /// <inheritdoc />
        public bool Equals(MatchedSignal? other)
        {
            if (other is null)
            {
                return false;
            }

            return Agent == other.Agent
                && Kind == other.Kind
                && Signal.Equals(other.Signal);
        }

        /// <inheritdoc />
        public override bool Equals(object? obj) => obj is MatchedSignal other && Equals(other);

        /// <inheritdoc />
        public override int GetHashCode() => HashCode.Combine(Agent, Signal, Kind);

        /// <inheritdoc />
        public override string ToString() => $"{Agent.ToSlug()} [{Kind.ToWireName()}]: {Signal}";

        /// <summary>Determines whether two <see cref="MatchedSignal"/> instances are equal.</summary>
        public static bool operator ==(MatchedSignal? left, MatchedSignal? right) => Equals(left, right);

        /// <summary>Determines whether two <see cref="MatchedSignal"/> instances are not equal.</summary>
        public static bool operator !=(MatchedSignal? left, MatchedSignal? right) => !Equals(left, right);
    }

    /// <summary>
    /// A notable environment variable that was inspected and intentionally ignored.
    /// </summary>
    public sealed class IgnoredSignal : IEquatable<IgnoredSignal>
    {
        /// <summary>
        /// Initializes a new <see cref="IgnoredSignal"/>.
        /// </summary>
        /// <param name="name">The environment variable name.</param>
        /// <param name="value">The observed environment variable value.</param>
        /// <param name="reason">Short explanation of why the signal did not establish identity.</param>
        public IgnoredSignal(string name, string value, string reason)
        {
            Name = name ?? throw new ArgumentNullException(nameof(name));
            Value = value ?? throw new ArgumentNullException(nameof(value));
            Reason = reason ?? throw new ArgumentNullException(nameof(reason));
        }

        /// <summary>Gets the environment variable name.</summary>
        public string Name { get; }

        /// <summary>Gets the observed environment variable value.</summary>
        public string Value { get; }

        /// <summary>Gets the short explanation of why the signal did not establish identity.</summary>
        public string Reason { get; }

        /// <inheritdoc />
        public bool Equals(IgnoredSignal? other)
        {
            if (other is null)
            {
                return false;
            }

            return string.Equals(Name, other.Name, StringComparison.Ordinal)
                && string.Equals(Value, other.Value, StringComparison.Ordinal)
                && string.Equals(Reason, other.Reason, StringComparison.Ordinal);
        }

        /// <inheritdoc />
        public override bool Equals(object? obj) => obj is IgnoredSignal other && Equals(other);

        /// <inheritdoc />
        public override int GetHashCode() =>
            HashCode.Combine(
                StringComparer.Ordinal.GetHashCode(Name),
                StringComparer.Ordinal.GetHashCode(Value),
                StringComparer.Ordinal.GetHashCode(Reason));

        /// <inheritdoc />
        public override string ToString() => $"{Name}={Value} ({Reason})";

        /// <summary>Determines whether two <see cref="IgnoredSignal"/> instances are equal.</summary>
        public static bool operator ==(IgnoredSignal? left, IgnoredSignal? right) => Equals(left, right);

        /// <summary>Determines whether two <see cref="IgnoredSignal"/> instances are not equal.</summary>
        public static bool operator !=(IgnoredSignal? left, IgnoredSignal? right) => !Equals(left, right);
    }

    /// <summary>
    /// Full diagnostic output from <see cref="Detector.Explain"/> or <see cref="AgentDetector.Explain"/>.
    /// </summary>
    public sealed class DetectionReport : IEquatable<DetectionReport>
    {
        /// <summary>
        /// Initializes a new <see cref="DetectionReport"/>.
        /// </summary>
        /// <param name="primary">The winning agent, or <see langword="null"/> if none matched.</param>
        /// <param name="matches">All distinct agents detected in priority order.</param>
        /// <param name="signals">Every individual signal that matched, in evaluation order.</param>
        /// <param name="ignored">Notable inspected environment variables that were ignored.</param>
        public DetectionReport(
            Agent? primary,
            IReadOnlyList<Agent> matches,
            IReadOnlyList<MatchedSignal> signals,
            IReadOnlyList<IgnoredSignal> ignored)
        {
            Primary = primary;
            Matches = matches ?? throw new ArgumentNullException(nameof(matches));
            Signals = signals ?? throw new ArgumentNullException(nameof(signals));
            Ignored = ignored ?? throw new ArgumentNullException(nameof(ignored));
        }

        /// <summary>Gets the winning agent (identical to <see cref="Detector.Detect"/>).</summary>
        public Agent? Primary { get; }

        /// <summary>
        /// Gets all distinct agents detected in priority order, starting with <see cref="Primary"/> when present.
        /// </summary>
        public IReadOnlyList<Agent> Matches { get; }

        /// <summary>
        /// Gets every individual signal that matched, in evaluation order, including refinements and secondary signals.
        /// </summary>
        public IReadOnlyList<MatchedSignal> Signals { get; }

        /// <summary>
        /// Gets notable inspected environment variables that were ignored (for example falsy <c>AGENT=false</c>,
        /// unknown legacy <c>AGENT</c>, or incomplete compound rules).
        /// </summary>
        public IReadOnlyList<IgnoredSignal> Ignored { get; }

        /// <inheritdoc />
        public bool Equals(DetectionReport? other)
        {
            if (other is null)
            {
                return false;
            }

            if (ReferenceEquals(this, other))
            {
                return true;
            }

            return Equals(Primary, other.Primary)
                && SequenceEquals(Matches, other.Matches)
                && SequenceEquals(Signals, other.Signals)
                && SequenceEquals(Ignored, other.Ignored);
        }

        /// <inheritdoc />
        public override bool Equals(object? obj) => obj is DetectionReport other && Equals(other);

        /// <inheritdoc />
        public override int GetHashCode()
        {
            var hash = new HashCode();
            hash.Add(Primary);
            hash.Add(Matches.Count);
            for (int i = 0; i < Matches.Count; i++)
            {
                hash.Add(Matches[i]);
            }
            hash.Add(Signals.Count);
            for (int i = 0; i < Signals.Count; i++)
            {
                hash.Add(Signals[i]);
            }
            hash.Add(Ignored.Count);
            for (int i = 0; i < Ignored.Count; i++)
            {
                hash.Add(Ignored[i]);
            }
            return hash.ToHashCode();
        }

        /// <summary>Determines whether two <see cref="DetectionReport"/> instances are equal.</summary>
        public static bool operator ==(DetectionReport? left, DetectionReport? right) => Equals(left, right);

        /// <summary>Determines whether two <see cref="DetectionReport"/> instances are not equal.</summary>
        public static bool operator !=(DetectionReport? left, DetectionReport? right) => !Equals(left, right);

        private static bool SequenceEquals<T>(IReadOnlyList<T> a, IReadOnlyList<T> b)
        {
            if (a.Count != b.Count)
            {
                return false;
            }

            var comparer = EqualityComparer<T>.Default;
            for (int i = 0; i < a.Count; i++)
            {
                if (!comparer.Equals(a[i], b[i]))
                {
                    return false;
                }
            }

            return true;
        }
    }
}
