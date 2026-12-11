package io.github.sdairs.isaiagent;

/**
 * Source of environment variables for {@link Detector}.
 */
@FunctionalInterface
public interface EnvSource {

    /**
     * Looks up an environment variable by name.
     *
     * @param name the environment variable name
     * @return the environment variable value, or {@code null} if unset
     */
    String get(String name);
}
