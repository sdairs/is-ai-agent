package io.github.sdairs.isaiagent;

import java.util.Objects;

/**
 * A single matching signal captured during {@link Detector#explain()}.
 *
 * @param agent agent identified by this signal
 * @param signal the matched signal
 * @param kind role of this signal in the detection precedence hierarchy
 */
public record MatchedSignal(AgentId agent, Signal signal, SignalKind kind) {

    /**
     * Creates a matched signal entry.
     *
     * @param agent agent identified by this signal
     * @param signal the matched signal
     * @param kind role of this signal in the detection precedence hierarchy
     */
    public MatchedSignal {
        Objects.requireNonNull(agent, "agent");
        Objects.requireNonNull(signal, "signal");
        Objects.requireNonNull(kind, "kind");
    }
}
