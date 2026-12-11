package io.github.sdairs.isaiagent;

/**
 * Classification of how a matched signal contributed to a {@link DetectionReport}.
 */
public enum SignalKind {
    /** Known agent identity asserted via {@code AI_AGENT} or {@code AGENT}. */
    GENERIC("generic"),
    /** Refinement marker (for example, {@code CLAUDE_CODE_IS_COWORK} refining Claude Code to Cowork). */
    REFINEMENT("refinement"),
    /** Tool-specific environment variable or compound rule. */
    TOOL_ENV("tool_env"),
    /** Filesystem marker check (for example, {@code /opt/.devin}). */
    FILE("file"),
    /** Fallback generic signal ({@code AGENT=1}, {@code AI_AGENT=true}, or unknown {@code AI_AGENT} name). */
    GENERIC_FALLBACK("generic_fallback");

    private final String wireName;

    SignalKind(String wireName) {
        this.wireName = wireName;
    }

    /**
     * Returns the stable lowercase wire name for this signal kind.
     *
     * @return the wire name (for example, {@code "tool_env"})
     */
    public String wireName() {
        return wireName;
    }
}
