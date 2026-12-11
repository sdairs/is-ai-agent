package io.github.sdairs.isaiagent;

import java.util.Objects;

/**
 * A notable environment variable that was inspected and intentionally ignored.
 *
 * @param name environment variable name
 * @param value observed environment variable value
 * @param reason short explanation of why the signal did not establish identity
 */
public record IgnoredSignal(String name, String value, String reason) {

    /**
     * Creates an ignored signal diagnostic entry.
     *
     * @param name environment variable name
     * @param value observed environment variable value
     * @param reason short explanation of why the signal was ignored
     */
    public IgnoredSignal {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(reason, "reason");
    }
}
