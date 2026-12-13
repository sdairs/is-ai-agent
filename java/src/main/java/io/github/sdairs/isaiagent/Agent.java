package io.github.sdairs.isaiagent;

import java.util.Objects;
import java.util.Optional;

/**
 * A detected AI coding agent and the primary signal that revealed it.
 *
 * @param id canonical identifier for the detected agent
 * @param name human-readable display name for the detected agent (for example, {@code "Claude Code"})
 * @param signal the primary environment variable or filesystem signal that triggered detection
 * @param sessionId opaque correlation ID for the detected harness when a supported source is present
 * @param traceparent raw W3C Trace Context {@code TRACEPARENT} from the environment, when non-blank
 */
public record Agent(
        AgentId id,
        String name,
        Signal signal,
        Optional<String> sessionId,
        Optional<String> traceparent) {

    /**
     * Creates a detected agent record, normalizing null optionals to {@link Optional#empty()}.
     *
     * @param id canonical identifier for the detected agent
     * @param name human-readable display name
     * @param signal primary signal that triggered detection
     * @param sessionId optional session/thread/trace correlation ID
     * @param traceparent optional raw W3C {@code TRACEPARENT} value
     */
    public Agent {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(signal, "signal");
        sessionId = sessionId == null ? Optional.empty() : sessionId;
        traceparent = traceparent == null ? Optional.empty() : traceparent;
    }

    /**
     * Returns {@code true} if this agent has a specific known identity (not {@link AgentId#UNKNOWN}).
     *
     * @return {@code true} when the agent identity is known
     */
    public boolean isKnown() {
        return id.isKnown();
    }

    /**
     * Returns {@code true} if this agent's {@link AgentId} equals {@code other}.
     *
     * @param other the agent identifier to compare against
     * @return {@code true} if the identifiers match
     */
    public boolean is(AgentId other) {
        return id == other;
    }

    /**
     * Returns the session ID namespaced with the canonical agent slug
     * ({@code "<slug>:<session_id>"}), avoiding collisions when correlating
     * sessions across multiple harnesses.
     *
     * @return the namespaced session ID, or empty when no session ID is present
     */
    public Optional<String> scopedSessionId() {
        return sessionId.map(s -> id.slug() + ":" + s);
    }

    /**
     * Extracts the 32-hex-digit trace-id from {@link #traceparent()}.
     *
     * @return the trace-id, or empty when {@code TRACEPARENT} is absent or malformed
     */
    public Optional<String> traceId() {
        return traceparent.flatMap(Agent::parseTraceparent).map(ParsedTraceparent::traceId);
    }

    /**
     * Extracts the 16-hex-digit parent-id (span-id) from {@link #traceparent()}.
     *
     * @return the parent-id, or empty when {@code TRACEPARENT} is absent or malformed
     */
    public Optional<String> parentId() {
        return traceparent.flatMap(Agent::parseTraceparent).map(ParsedTraceparent::parentId);
    }

    /**
     * Returns whether the W3C Trace Context {@code sampled} flag (bit 0 of {@code trace-flags})
     * is set in {@link #traceparent()}.
     *
     * @return {@code true} or {@code false} when a valid {@code TRACEPARENT} is present, or empty
     */
    public Optional<Boolean> traceSampled() {
        return traceparent.flatMap(Agent::parseTraceparent).map(tp -> (tp.flags() & 0x01) != 0);
    }

    private record ParsedTraceparent(String traceId, String parentId, int flags) {}

    private static Optional<ParsedTraceparent> parseTraceparent(String raw) {
        // W3C Trace Context: version "-" trace-id "-" parent-id "-" trace-flags
        // (future versions != "00" may append additional "-" delimited fields).
        String[] parts = raw.split("-", -1);
        if (parts.length < 4) {
            return Optional.empty();
        }
        String version = parts[0];
        String traceId = parts[1];
        String parentId = parts[2];
        String flagsStr = parts[3];
        if (version.equals("00") && parts.length > 4) {
            return Optional.empty();
        }
        boolean valid =
                isLowerHex(version, 2)
                        && !version.equals("ff")
                        && isLowerHex(traceId, 32)
                        && hasNonZeroHex(traceId)
                        && isLowerHex(parentId, 16)
                        && hasNonZeroHex(parentId)
                        && isLowerHex(flagsStr, 2);
        if (!valid) {
            return Optional.empty();
        }
        int flags = Integer.parseInt(flagsStr, 16);
        return Optional.of(new ParsedTraceparent(traceId, parentId, flags));
    }

    private static boolean isLowerHex(String value, int expectedLen) {
        if (value.length() != expectedLen) {
            return false;
        }
        for (int i = 0; i < expectedLen; i++) {
            char c = value.charAt(i);
            boolean hex = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
            if (!hex) {
                return false;
            }
        }
        return true;
    }

    private static boolean hasNonZeroHex(String value) {
        for (int i = 0; i < value.length(); i++) {
            if (value.charAt(i) != '0') {
                return true;
            }
        }
        return false;
    }
}
