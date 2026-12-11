package io.github.sdairs.isaiagent;

import java.util.Objects;

/**
 * The primary signal that triggered detection of an AI coding agent.
 */
public sealed interface Signal permits Signal.EnvVar, Signal.File {

    /**
     * Returns a human-readable description of this signal (for example,
     * {@code "env CLAUDECODE=1"} or {@code "file /opt/.devin"}).
     *
     * @return a formatted description of the signal
     */
    String describe();

    /**
     * An environment variable matched a detection rule.
     *
     * @param name environment variable name
     * @param value observed environment variable value
     */
    record EnvVar(String name, String value) implements Signal {

        /**
         * Creates an environment variable signal.
         *
         * @param name environment variable name
         * @param value observed environment variable value
         */
        public EnvVar {
            Objects.requireNonNull(name, "name");
            Objects.requireNonNull(value, "value");
        }

        @Override
        public String describe() {
            return "env " + name + "=" + value;
        }
    }

    /**
     * A marker file existed on the filesystem.
     *
     * @param path filesystem path that matched
     */
    record File(String path) implements Signal {

        /**
         * Creates a filesystem marker signal.
         *
         * @param path filesystem path that matched
         */
        public File {
            Objects.requireNonNull(path, "path");
        }

        @Override
        public String describe() {
            return "file " + path;
        }
    }
}
