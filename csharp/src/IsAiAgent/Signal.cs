#nullable enable

using System;

namespace IsAiAgent
{
    /// <summary>
    /// The signal that triggered an AI agent detection.
    /// Subclasses are <see cref="EnvVarSignal"/> and <see cref="FileSignal"/>.
    /// </summary>
    public abstract class Signal : IEquatable<Signal>
    {
        internal Signal()
        {
        }

        /// <inheritdoc />
        public abstract bool Equals(Signal? other);

        /// <inheritdoc />
        public sealed override bool Equals(object? obj) => obj is Signal other && Equals(other);

        /// <inheritdoc />
        public abstract override int GetHashCode();

        /// <inheritdoc />
        public abstract override string ToString();

        /// <summary>Determines whether two <see cref="Signal"/> instances are equal.</summary>
        public static bool operator ==(Signal? left, Signal? right) => Equals(left, right);

        /// <summary>Determines whether two <see cref="Signal"/> instances are not equal.</summary>
        public static bool operator !=(Signal? left, Signal? right) => !Equals(left, right);
    }

    /// <summary>
    /// An environment variable signal that matched a detection rule.
    /// </summary>
    public sealed class EnvVarSignal : Signal, IEquatable<EnvVarSignal>
    {
        /// <summary>
        /// Initializes a new <see cref="EnvVarSignal"/>.
        /// </summary>
        /// <param name="name">The environment variable name.</param>
        /// <param name="value">The observed environment variable value.</param>
        public EnvVarSignal(string name, string value)
        {
            Name = name ?? throw new ArgumentNullException(nameof(name));
            Value = value ?? throw new ArgumentNullException(nameof(value));
        }

        /// <summary>Gets the environment variable name.</summary>
        public string Name { get; }

        /// <summary>Gets the observed environment variable value.</summary>
        public string Value { get; }

        /// <inheritdoc />
        public bool Equals(EnvVarSignal? other)
        {
            if (other is null)
            {
                return false;
            }

            return string.Equals(Name, other.Name, StringComparison.Ordinal)
                && string.Equals(Value, other.Value, StringComparison.Ordinal);
        }

        /// <inheritdoc />
        public override bool Equals(Signal? other) => other is EnvVarSignal env && Equals(env);

        /// <inheritdoc />
        public override int GetHashCode() =>
            HashCode.Combine(
                1,
                StringComparer.Ordinal.GetHashCode(Name),
                StringComparer.Ordinal.GetHashCode(Value));

        /// <summary>Returns <c>"env NAME=VALUE"</c>.</summary>
        public override string ToString() => $"env {Name}={Value}";
    }

    /// <summary>
    /// A filesystem marker signal that matched a detection rule.
    /// </summary>
    public sealed class FileSignal : Signal, IEquatable<FileSignal>
    {
        /// <summary>
        /// Initializes a new <see cref="FileSignal"/>.
        /// </summary>
        /// <param name="path">The filesystem path that matched.</param>
        public FileSignal(string path)
        {
            Path = path ?? throw new ArgumentNullException(nameof(path));
        }

        /// <summary>Gets the filesystem path that matched.</summary>
        public string Path { get; }

        /// <inheritdoc />
        public bool Equals(FileSignal? other) =>
            other is not null && string.Equals(Path, other.Path, StringComparison.Ordinal);

        /// <inheritdoc />
        public override bool Equals(Signal? other) => other is FileSignal file && Equals(file);

        /// <inheritdoc />
        public override int GetHashCode() =>
            HashCode.Combine(2, StringComparer.Ordinal.GetHashCode(Path));

        /// <summary>Returns <c>"file PATH"</c>.</summary>
        public override string ToString() => $"file {Path}";
    }
}
