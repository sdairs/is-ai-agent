package io.github.sdairs.isaiagent;

import io.github.sdairs.isaiagent.GeneratedRules.EnvMatch;
import io.github.sdairs.isaiagent.GeneratedRules.EnvPredicate;
import io.github.sdairs.isaiagent.GeneratedRules.FileSignal;
import io.github.sdairs.isaiagent.GeneratedRules.NearMiss;
import io.github.sdairs.isaiagent.GeneratedRules.Refinement;
import io.github.sdairs.isaiagent.GeneratedRules.Rule;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Predicate;

/**
 * Configurable AI coding agent detector for live processes, captured environment
 * maps, or sandboxed environments without filesystem access.
 */
public final class Detector {

    private static final Predicate<String> NO_FILES = path -> false;
    private static final Predicate<String> REAL_FILES = path -> Files.exists(Path.of(path));

    private final EnvSource env;
    private final Predicate<String> fileExists;

    private Detector(EnvSource env, Predicate<String> fileExists) {
        this.env = Objects.requireNonNull(env, "env");
        this.fileExists = Objects.requireNonNull(fileExists, "fileExists");
    }

    /**
     * Creates a detector inspecting the live process environment and filesystem.
     *
     * @return a detector backed by {@link System#getenv(String)} and {@link Files#exists}
     */
    public static Detector process() {
        return new Detector(System::getenv, REAL_FILES);
    }

    /**
     * Creates a detector backed by the given map with filesystem checks disabled.
     *
     * @param env environment variable map
     * @return a detector inspecting {@code env} without filesystem checks
     */
    public static Detector fromEnv(Map<String, String> env) {
        Objects.requireNonNull(env, "env");
        return new Detector(env::get, NO_FILES);
    }

    /**
     * Creates a detector backed by a custom {@link EnvSource} with filesystem checks disabled.
     *
     * @param env environment variable lookup function
     * @return a detector inspecting {@code env} without filesystem checks
     */
    public static Detector fromEnv(EnvSource env) {
        return new Detector(env, NO_FILES);
    }

    /**
     * Returns a copy of this detector with all filesystem marker checks disabled.
     *
     * @return a detector with filesystem checks disabled
     */
    public Detector noFilesystem() {
        return new Detector(env, NO_FILES);
    }

    /**
     * Returns a copy of this detector with a custom filesystem existence predicate.
     *
     * @param fileExists predicate returning {@code true} when a marker path exists
     * @return a detector using {@code fileExists}
     */
    public Detector withFileExists(Predicate<String> fileExists) {
        return new Detector(env, Objects.requireNonNull(fileExists, "fileExists"));
    }

    /**
     * Returns {@code true} if any AI coding agent signal is present.
     *
     * @return {@code true} if running under a detected AI agent
     */
    public boolean isAiAgent() {
        for (String varName : GeneratedRules.GENERIC_VARS) {
            String value = genericValue(env.get(varName));
            if (value != null) {
                AgentId id = classifyGenericValue(value);
                if (id.isKnown() || varName.equals("AI_AGENT") || isTruthy(value)) {
                    return true;
                }
            }
        }
        for (Rule rule : GeneratedRules.RULES) {
            if (rule.predicate().matches(env)) {
                return true;
            }
        }
        for (FileSignal fs : GeneratedRules.FILE_SIGNALS) {
            if (fileExists.test(fs.path())) {
                return true;
            }
        }
        return false;
    }

    /**
     * Detects the primary AI coding agent, if any.
     *
     * @return the primary detected agent, or empty if no agent signal matched
     */
    public Optional<Agent> detect() {
        Agent genericFallback = null;
        for (String varName : GeneratedRules.GENERIC_VARS) {
            String value = genericValue(env.get(varName));
            if (value != null) {
                AgentId id = classifyGenericValue(value);
                if (!id.isKnown() && varName.equals("AGENT") && !isTruthy(value)) {
                    continue;
                }
                Agent agent = buildAgent(id, new Signal.EnvVar(varName, value));
                if (id.isKnown()) {
                    return Optional.of(agent);
                }
                if (genericFallback == null) {
                    genericFallback = agent;
                }
            }
        }

        for (Rule rule : GeneratedRules.RULES) {
            EnvMatch matched = rule.predicate().read(env);
            if (matched != null) {
                return Optional.of(
                        buildAgent(rule.agent(), new Signal.EnvVar(matched.name(), matched.value())));
            }
        }

        for (FileSignal fs : GeneratedRules.FILE_SIGNALS) {
            if (fileExists.test(fs.path())) {
                return Optional.of(buildAgent(fs.agent(), new Signal.File(fs.path())));
            }
        }

        return Optional.ofNullable(genericFallback);
    }

    /**
     * Detects all distinct AI coding agents present, in priority order.
     *
     * @return an unmodifiable list of detected agents
     */
    public List<Agent> detectAll() {
        return explain().matches();
    }

    /**
     * Runs full diagnostic detection, including secondary signals and ignored
     * near-miss environment variables.
     *
     * @return the complete {@link DetectionReport}
     */
    public DetectionReport explain() {
        List<Agent> matches = new ArrayList<>();
        List<MatchedSignal> signals = new ArrayList<>();
        List<IgnoredSignal> ignored = new ArrayList<>();
        List<FallbackEntry> fallbacks = new ArrayList<>();

        // 1. Generic AI_AGENT / AGENT
        for (String varName : GeneratedRules.GENERIC_VARS) {
            String raw = env.get(varName);
            if (raw == null) {
                continue;
            }
            if (raw.strip().isEmpty()) {
                ignored.add(new IgnoredSignal(varName, raw, "blank generic value"));
                continue;
            }
            if (isFalsy(raw)) {
                ignored.add(new IgnoredSignal(varName, raw, "explicitly falsy generic value"));
                continue;
            }
            AgentId id = classifyGenericValue(raw);
            if (id.isKnown()) {
                pushAgent(matches, signals, id, new Signal.EnvVar(varName, raw), SignalKind.GENERIC);
            } else if (varName.equals("AGENT") && !isTruthy(raw)) {
                ignored.add(new IgnoredSignal(varName, raw, "unrecognized legacy AGENT value"));
            } else {
                Signal signal = new Signal.EnvVar(varName, raw);
                Agent agent = buildAgent(AgentId.UNKNOWN, signal);
                fallbacks.add(
                        new FallbackEntry(
                                agent,
                                new MatchedSignal(
                                        AgentId.UNKNOWN, signal, SignalKind.GENERIC_FALLBACK)));
            }
        }

        // 2. Unified declarative RULES
        for (Rule rule : GeneratedRules.RULES) {
            EnvMatch matched = rule.predicate().read(env);
            if (matched != null) {
                pushAgent(
                        matches,
                        signals,
                        rule.agent(),
                        new Signal.EnvVar(matched.name(), matched.value()),
                        SignalKind.TOOL_ENV);
            }
        }

        // 3. Filesystem markers
        for (FileSignal fs : GeneratedRules.FILE_SIGNALS) {
            if (fileExists.test(fs.path())) {
                pushAgent(matches, signals, fs.agent(), new Signal.File(fs.path()), SignalKind.FILE);
            }
        }

        // 4. Generic fallbacks (only become primary when no specific rule matched)
        for (FallbackEntry entry : fallbacks) {
            signals.add(entry.signal());
            if (matches.isEmpty()) {
                matches.add(entry.agent());
            }
        }

        // 5. Near-miss diagnostics for guarded / compound rules
        for (NearMiss nm : GeneratedRules.NEAR_MISSES) {
            EnvMatch matched = nm.when().read(env);
            if (matched != null && !nm.unless().matches(env)) {
                ignored.add(new IgnoredSignal(matched.name(), matched.value(), nm.reason()));
            }
        }

        Optional<Agent> primary = matches.isEmpty() ? Optional.empty() : Optional.of(matches.get(0));
        return new DetectionReport(primary, matches, signals, ignored);
    }

    private record FallbackEntry(Agent agent, MatchedSignal signal) {}

    private record RefinementResult(AgentId id, EnvMatch match) {}

    private void pushAgent(
            List<Agent> matches,
            List<MatchedSignal> signals,
            AgentId id,
            Signal signal,
            SignalKind kind) {
        RefinementResult refined = refineAgent(id);
        AgentId refinedId = refined.id();
        Agent agent =
                new Agent(
                        refinedId,
                        refinedId.displayName(),
                        signal,
                        sessionIdFor(refinedId),
                        nonblank(env.get(GeneratedRules.TRACEPARENT_VAR)));
        signals.add(new MatchedSignal(id, signal, kind));
        if (refined.match() != null) {
            signals.add(
                    new MatchedSignal(
                            refinedId,
                            new Signal.EnvVar(refined.match().name(), refined.match().value()),
                            SignalKind.REFINEMENT));
        }
        boolean alreadyPresent = false;
        for (Agent existing : matches) {
            if (existing.id() == agent.id()) {
                alreadyPresent = true;
                break;
            }
        }
        if (!alreadyPresent) {
            matches.add(agent);
        }
    }

    private RefinementResult refineAgent(AgentId id) {
        for (Refinement ref : GeneratedRules.REFINEMENTS) {
            if (id == ref.from()) {
                EnvMatch matched = ref.predicate().read(env);
                if (matched != null) {
                    return new RefinementResult(ref.to(), matched);
                }
            }
        }
        return new RefinementResult(id, null);
    }

    private Agent buildAgent(AgentId id, Signal signal) {
        AgentId refinedId = refineAgent(id).id();
        return new Agent(
                refinedId,
                refinedId.displayName(),
                signal,
                sessionIdFor(refinedId),
                nonblank(env.get(GeneratedRules.TRACEPARENT_VAR)));
    }

    private Optional<String> sessionIdFor(AgentId id) {
        for (EnvPredicate pred : id.sessionRules()) {
            EnvMatch matched = pred.read(env);
            if (matched != null) {
                return Optional.of(matched.value());
            }
        }
        return Optional.empty();
    }

    private static Optional<String> nonblank(String v) {
        return (v != null && !v.strip().isEmpty()) ? Optional.of(v) : Optional.empty();
    }

    private static String genericValue(String v) {
        if (v == null || v.strip().isEmpty() || isFalsy(v)) {
            return null;
        }
        return v;
    }

    private static boolean isFalsy(String value) {
        String trimmed = value.strip();
        for (String falsy : GeneratedRules.FALSY_VALUES) {
            if (GeneratedRules.equalsIgnoreAsciiCase(trimmed, falsy)) {
                return true;
            }
        }
        return false;
    }

    private static boolean isTruthy(String value) {
        String trimmed = value.strip();
        for (String truthy : GeneratedRules.TRUTHY_VALUES) {
            if (GeneratedRules.equalsIgnoreAsciiCase(trimmed, truthy)) {
                return true;
            }
        }
        return false;
    }

    static AgentId classifyGenericValue(String value) {
        String trimmed = value.strip();
        AgentId whole = GeneratedRules.classifyAgentValue(trimmed);
        if (whole.isKnown()) {
            return whole;
        }

        String base;
        int atIndex = trimmed.indexOf('@');
        if (atIndex >= 0) {
            String head = trimmed.substring(0, atIndex);
            AgentId byAt = GeneratedRules.classifyAgentValue(head);
            if (byAt.isKnown()) {
                return byAt;
            }
            base = head;
        } else {
            base = trimmed;
        }

        int underscoreIndex = base.indexOf('_');
        if (underscoreIndex >= 0 && underscoreIndex + 1 < base.length()) {
            char next = base.charAt(underscoreIndex + 1);
            if (next >= '0' && next <= '9') {
                return GeneratedRules.classifyAgentValue(base.substring(0, underscoreIndex));
            }
        }

        return AgentId.UNKNOWN;
    }
}
