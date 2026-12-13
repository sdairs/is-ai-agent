package io.github.sdairs.isaiagent;

import io.github.sdairs.isaiagent.GeneratedRules.ConditionalRemoval;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

/**
 * Top-level entry points for detecting AI coding agents and managing child
 * process environments.
 */
public final class IsAiAgent {

    private IsAiAgent() {}

    /**
     * Returns {@code true} if any AI coding agent signal is present in the live process.
     *
     * @return {@code true} if the current process appears to be invoked by an AI agent
     */
    public static boolean isAiAgent() {
        return Detector.process().isAiAgent();
    }

    /**
     * Detects the primary AI coding agent in the live process, if any.
     *
     * @return the primary detected agent, or empty if no agent signal matched
     */
    public static Optional<Agent> detect() {
        return Detector.process().detect();
    }

    /**
     * Detects all distinct AI coding agents present in the live process, in priority order.
     *
     * @return an unmodifiable list of detected agents
     */
    public static List<Agent> detectAll() {
        return Detector.process().detectAll();
    }

    /**
     * Runs full diagnostic detection on the live process, returning the winning
     * agent, all matched signals, and ignored near-miss environment variables.
     *
     * @return the complete {@link DetectionReport}
     */
    public static DetectionReport explain() {
        return Detector.process().explain();
    }

    /**
     * Returns all environment variable names consulted during detection (including
     * generic vars, tool rules, session IDs, and {@code TRACEPARENT}).
     *
     * @return an unmodifiable list of consulted environment variable names
     */
    public static List<String> detectionEnvVars() {
        return GeneratedRules.DETECTION_ENV_VARS;
    }

    /**
     * Returns a copy of {@code env} with AI agent detection and session environment
     * variables removed while preserving standard shell variables ({@code PATH},
     * {@code HOME}, {@code USER}, {@code TMPDIR}, etc.).
     *
     * <p>Shared ambient variables such as {@code PS1}, {@code PROMPT_COMMAND},
     * {@code PAGER}, {@code AWS_EXECUTION_ENV}, and {@code OR_APP_NAME} are removed
     * only when their value matches an agent signal.
     *
     * @param env the source environment map
     * @return a new map with agent markers scrubbed
     */
    public static Map<String, String> scrubEnv(Map<String, String> env) {
        Objects.requireNonNull(env, "env");
        Map<String, String> out = new LinkedHashMap<>(env);
        for (String varName : GeneratedRules.DETECTION_ENV_VARS) {
            if (!GeneratedRules.SHARED_AMBIENT_VARS.contains(varName)) {
                out.remove(varName);
            }
        }
        EnvSource lookup = env::get;
        for (ConditionalRemoval removal : GeneratedRules.SCRUB_CONDITIONAL_REMOVALS) {
            if (removal.predicate().matches(lookup)) {
                out.remove(removal.varName());
            }
        }
        return out;
    }

    /**
     * Scrubs inherited AI agent markers from {@code env} (via {@link #scrubEnv(Map)})
     * and sets {@code AI_AGENT} to {@code id}'s canonical slug so a child or
     * simulated environment sees a clean, deterministic agent identity.
     *
     * @param env the source environment map
     * @param id the agent identity to impersonate
     * @return a new map scrubbed and configured for {@code id}
     */
    public static Map<String, String> impersonateEnv(Map<String, String> env, AgentId id) {
        Objects.requireNonNull(id, "id");
        Map<String, String> out = scrubEnv(env);
        out.put(GeneratedRules.GENERIC_VARS.get(0), id.slug());
        return out;
    }

    /**
     * Removes AI agent detection and session environment variables from
     * {@code processBuilder}'s environment while preserving standard shell variables.
     *
     * <p>Shared ambient variables are removed only when the builder's current
     * environment value matches an agent signal.
     *
     * @param processBuilder the {@link ProcessBuilder} to scrub in place
     * @return the same {@code processBuilder} for chaining
     */
    public static ProcessBuilder scrub(ProcessBuilder processBuilder) {
        Objects.requireNonNull(processBuilder, "processBuilder");
        Map<String, String> env = processBuilder.environment();
        Map<String, String> snapshot = new HashMap<>(env);
        for (String varName : GeneratedRules.DETECTION_ENV_VARS) {
            if (!GeneratedRules.SHARED_AMBIENT_VARS.contains(varName)) {
                env.remove(varName);
            }
        }
        EnvSource lookup = snapshot::get;
        for (ConditionalRemoval removal : GeneratedRules.SCRUB_CONDITIONAL_REMOVALS) {
            if (removal.predicate().matches(lookup)) {
                env.remove(removal.varName());
            }
        }
        return processBuilder;
    }

    /**
     * Scrubs inherited AI agent markers from {@code processBuilder} (via
     * {@link #scrub(ProcessBuilder)}) and sets {@code AI_AGENT} to {@code id}'s
     * canonical slug so the child process sees a clean, deterministic agent
     * environment.
     *
     * @param processBuilder the {@link ProcessBuilder} to configure in place
     * @param id the agent identity to impersonate
     * @return the same {@code processBuilder} for chaining
     */
    public static ProcessBuilder impersonate(ProcessBuilder processBuilder, AgentId id) {
        Objects.requireNonNull(id, "id");
        scrub(processBuilder).environment().put(GeneratedRules.GENERIC_VARS.get(0), id.slug());
        return processBuilder;
    }
}
