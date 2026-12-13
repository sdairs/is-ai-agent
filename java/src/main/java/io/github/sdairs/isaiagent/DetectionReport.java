package io.github.sdairs.isaiagent;

import java.util.List;
import java.util.Objects;
import java.util.Optional;

/**
 * Full diagnostic output from {@link Detector#explain()} and {@link IsAiAgent#explain()}.
 *
 * @param primary the winning agent (identical to {@link Detector#detect()})
 * @param matches all distinct agents detected in priority order, starting with {@code primary} when present
 * @param signals every individual signal that matched in evaluation order, including refinements and fallbacks
 * @param ignored notable inspected environment variables that were intentionally ignored
 */
public record DetectionReport(
        Optional<Agent> primary,
        List<Agent> matches,
        List<MatchedSignal> signals,
        List<IgnoredSignal> ignored) {

    /**
     * Creates a detection report with unmodifiable defensive copies of all lists.
     *
     * @param primary the winning agent, or empty if no agent was detected
     * @param matches all distinct detected agents in priority order
     * @param signals every individual matched signal in evaluation order
     * @param ignored notable inspected environment variables that were ignored
     */
    public DetectionReport {
        primary = primary == null ? Optional.empty() : primary;
        matches = List.copyOf(Objects.requireNonNull(matches, "matches"));
        signals = List.copyOf(Objects.requireNonNull(signals, "signals"));
        ignored = List.copyOf(Objects.requireNonNull(ignored, "ignored"));
    }
}
