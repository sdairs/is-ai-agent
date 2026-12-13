package io.github.sdairs.isaiagent;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;

/**
 * Zero-dependency Java conformance driver for {@code spec/conformance.json}.
 *
 * <p>Protocol:
 * <pre>
 *   stdin:  {"list_agents": true, "cases": [...]}
 *   stdout: {"agents": [...], "results": [...]}
 * </pre>
 */
public final class ConformanceDriver {

    private ConformanceDriver() {}

    public static void main(String[] args) throws IOException {
        String input = new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
        JsonParser parser = new JsonParser(input);
        Map<String, Object> root = asObj(parser.parseValue());

        boolean listAgents = root.containsKey("list_agents") && asBool(root.get("list_agents"));
        List<Object> cases = root.containsKey("cases") ? asArr(root.get("cases")) : List.of();

        String agentsJson = listAgents ? renderAgents() : "[]";
        StringBuilder resultsJson = new StringBuilder();
        resultsJson.append('[');
        for (int i = 0; i < cases.size(); i++) {
            if (i > 0) {
                resultsJson.append(',');
            }
            resultsJson.append(runCase(asObj(cases.get(i))));
        }
        resultsJson.append(']');

        String output = "{\"agents\":" + agentsJson + ",\"results\":" + resultsJson + "}\n";
        System.out.write(output.getBytes(StandardCharsets.UTF_8));
        System.out.flush();
    }

    private static String renderAgents() {
        StringBuilder sb = new StringBuilder();
        sb.append('[');
        List<AgentId> all = AgentId.all();
        for (int i = 0; i < all.size(); i++) {
            if (i > 0) {
                sb.append(',');
            }
            AgentId id = all.get(i);
            sb.append("{\"id\":")
                    .append(jsonStr(id.slug()))
                    .append(",\"name\":")
                    .append(jsonStr(id.displayName()))
                    .append(",\"aliases\":[");
            List<String> aliases = id.aliases();
            for (int j = 0; j < aliases.size(); j++) {
                if (j > 0) {
                    sb.append(',');
                }
                sb.append(jsonStr(aliases.get(j)));
            }
            sb.append("],\"has_session_id\":")
                    .append(id.hasSessionIdSupport())
                    .append('}');
        }
        sb.append(']');
        return sb.toString();
    }

    private static String runCase(Map<String, Object> testCase) {
        String id = asStr(requireKey(testCase, "id"));
        String kind = asStr(requireKey(testCase, "kind"));
        return switch (kind) {
            case "explain" -> runExplainCase(id, testCase);
            case "parse_agent_id" -> runParseAgentIdCase(id, testCase);
            case "from_generic_env" -> runFromGenericEnvCase(id, testCase);
            case "scrub_env" -> runScrubEnvCase(id, testCase);
            default -> throw new IllegalArgumentException("unknown conformance case kind: " + kind);
        };
    }

    private static String runExplainCase(String id, Map<String, Object> testCase) {
        Map<String, String> env = envMapFromJson(requireKey(testCase, "env"));
        Set<String> files = new HashSet<>();
        if (testCase.containsKey("files") && testCase.get("files") != null) {
            for (Object item : asArr(testCase.get("files"))) {
                files.add(asStr(item));
            }
        }
        Detector detector = Detector.fromEnv(env).withFileExists(files::contains);
        boolean isAgent = detector.isAiAgent();
        Optional<Agent> detected = detector.detect();
        List<Agent> all = detector.detectAll();
        DetectionReport report = detector.explain();

        StringBuilder sb = new StringBuilder();
        sb.append("{\"id\":")
                .append(jsonStr(id))
                .append(",\"is_ai_agent\":")
                .append(isAgent)
                .append(",\"detect\":")
                .append(optAgentToJson(detected))
                .append(",\"detect_all\":[");
        for (int i = 0; i < all.size(); i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(agentToJson(all.get(i)));
        }
        sb.append("],\"explain\":").append(reportToJson(report)).append('}');
        return sb.toString();
    }

    private static String runParseAgentIdCase(String id, Map<String, Object> testCase) {
        String input = asStr(requireKey(testCase, "input"));
        Optional<AgentId> parsed = AgentId.tryParse(input);
        if (parsed.isPresent()) {
            return "{\"id\":"
                    + jsonStr(id)
                    + ",\"ok\":true,\"agent_id\":"
                    + jsonStr(parsed.get().slug())
                    + "}";
        }
        return "{\"id\":" + jsonStr(id) + ",\"ok\":false,\"agent_id\":null}";
    }

    private static String runFromGenericEnvCase(String id, Map<String, Object> testCase) {
        String input = asStr(requireKey(testCase, "input"));
        Optional<String> slug = AgentId.fromGenericEnv(input).map(AgentId::slug);
        return "{\"id\":" + jsonStr(id) + ",\"agent_id\":" + jsonOptStr(slug) + "}";
    }

    private static String runScrubEnvCase(String id, Map<String, Object> testCase) {
        Map<String, String> env = envMapFromJson(requireKey(testCase, "env"));
        Object impersonate = testCase.get("impersonate");
        Map<String, String> out;
        if (impersonate == null) {
            out = IsAiAgent.scrubEnv(env);
        } else if (impersonate instanceof String slug) {
            AgentId target = AgentId.parse(slug);
            out = IsAiAgent.impersonateEnv(env, target);
        } else {
            throw new IllegalArgumentException("unexpected impersonate value: " + impersonate);
        }
        return "{\"id\":" + jsonStr(id) + ",\"env\":" + envMapToJson(out) + "}";
    }

    private static String signalToJson(Signal signal) {
        if (signal instanceof Signal.EnvVar envVar) {
            return "{\"type\":\"env\",\"name\":"
                    + jsonStr(envVar.name())
                    + ",\"value\":"
                    + jsonStr(envVar.value())
                    + "}";
        }
        if (signal instanceof Signal.File file) {
            return "{\"type\":\"file\",\"path\":" + jsonStr(file.path()) + "}";
        }
        return "{\"type\":\"unknown\"}";
    }

    private static String agentToJson(Agent agent) {
        return "{\"id\":"
                + jsonStr(agent.id().slug())
                + ",\"name\":"
                + jsonStr(agent.name())
                + ",\"is_known\":"
                + agent.isKnown()
                + ",\"signal\":"
                + signalToJson(agent.signal())
                + ",\"session_id\":"
                + jsonOptStr(agent.sessionId())
                + ",\"scoped_session_id\":"
                + jsonOptStr(agent.scopedSessionId())
                + ",\"traceparent\":"
                + jsonOptStr(agent.traceparent())
                + ",\"trace_id\":"
                + jsonOptStr(agent.traceId())
                + ",\"parent_id\":"
                + jsonOptStr(agent.parentId())
                + ",\"trace_sampled\":"
                + jsonOptBool(agent.traceSampled())
                + "}";
    }

    private static String optAgentToJson(Optional<Agent> agent) {
        return agent.map(ConformanceDriver::agentToJson).orElse("null");
    }

    private static String matchedSignalToJson(MatchedSignal sig) {
        return "{\"agent\":"
                + jsonStr(sig.agent().slug())
                + ",\"kind\":"
                + jsonStr(sig.kind().wireName())
                + ",\"signal\":"
                + signalToJson(sig.signal())
                + "}";
    }

    private static String ignoredSignalToJson(IgnoredSignal ig) {
        return "{\"name\":"
                + jsonStr(ig.name())
                + ",\"value\":"
                + jsonStr(ig.value())
                + ",\"reason\":"
                + jsonStr(ig.reason())
                + "}";
    }

    private static String reportToJson(DetectionReport report) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\"primary\":").append(optAgentToJson(report.primary())).append(",\"matches\":[");
        List<Agent> matches = report.matches();
        for (int i = 0; i < matches.size(); i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(agentToJson(matches.get(i)));
        }
        sb.append("],\"signals\":[");
        List<MatchedSignal> signals = report.signals();
        for (int i = 0; i < signals.size(); i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(matchedSignalToJson(signals.get(i)));
        }
        sb.append("],\"ignored\":[");
        List<IgnoredSignal> ignored = report.ignored();
        for (int i = 0; i < ignored.size(); i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(ignoredSignalToJson(ignored.get(i)));
        }
        sb.append("]}");
        return sb.toString();
    }

    private static Map<String, String> envMapFromJson(Object value) {
        Map<String, Object> obj = asObj(value);
        Map<String, String> map = new TreeMap<>();
        for (Map.Entry<String, Object> entry : obj.entrySet()) {
            map.put(entry.getKey(), asStr(entry.getValue()));
        }
        return map;
    }

    private static String envMapToJson(Map<String, String> map) {
        Map<String, String> sorted = new TreeMap<>(map);
        StringBuilder sb = new StringBuilder();
        sb.append('{');
        boolean first = true;
        for (Map.Entry<String, String> entry : sorted.entrySet()) {
            if (!first) {
                sb.append(',');
            }
            first = false;
            sb.append(jsonStr(entry.getKey())).append(':').append(jsonStr(entry.getValue()));
        }
        sb.append('}');
        return sb.toString();
    }

    private static String jsonStr(String value) {
        StringBuilder sb = new StringBuilder(value.length() + 2);
        sb.append('"');
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\b' -> sb.append("\\b");
                case '\f' -> sb.append("\\f");
                case '\n' -> sb.append("\\n");
                case '\r' -> sb.append("\\r");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
                }
            }
        }
        sb.append('"');
        return sb.toString();
    }

    private static String jsonOptStr(Optional<String> value) {
        return value.map(ConformanceDriver::jsonStr).orElse("null");
    }

    private static String jsonOptBool(Optional<Boolean> value) {
        return value.map(b -> b ? "true" : "false").orElse("null");
    }

    private static Object requireKey(Map<String, Object> map, String key) {
        if (!map.containsKey(key)) {
            throw new IllegalArgumentException("missing required key: " + key);
        }
        return map.get(key);
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asObj(Object value) {
        if (value instanceof Map<?, ?> map) {
            return (Map<String, Object>) map;
        }
        throw new IllegalArgumentException("expected JSON object, got: " + value);
    }

    @SuppressWarnings("unchecked")
    private static List<Object> asArr(Object value) {
        if (value instanceof List<?> list) {
            return (List<Object>) list;
        }
        throw new IllegalArgumentException("expected JSON array, got: " + value);
    }

    private static String asStr(Object value) {
        if (value instanceof String s) {
            return s;
        }
        throw new IllegalArgumentException("expected JSON string, got: " + value);
    }

    private static boolean asBool(Object value) {
        if (value instanceof Boolean b) {
            return b;
        }
        throw new IllegalArgumentException("expected JSON boolean, got: " + value);
    }

    private static final class JsonParser {
        private final String src;
        private int pos;

        JsonParser(String src) {
            this.src = src;
        }

        private void skipWs() {
            while (pos < src.length()) {
                char c = src.charAt(pos);
                if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                    pos++;
                } else {
                    break;
                }
            }
        }

        private char peek() {
            if (pos >= src.length()) {
                throw new IllegalArgumentException("unexpected EOF at pos " + pos);
            }
            return src.charAt(pos);
        }

        private void expect(char expected) {
            skipWs();
            char actual = peek();
            if (actual != expected) {
                throw new IllegalArgumentException(
                        "expected '" + expected + "' at pos " + pos + ", got '" + actual + "'");
            }
            pos++;
        }

        Object parseValue() {
            skipWs();
            char c = peek();
            return switch (c) {
                case '{' -> parseObject();
                case '[' -> parseArray();
                case '"' -> parseString();
                case 't' -> {
                    consume("true");
                    yield Boolean.TRUE;
                }
                case 'f' -> {
                    consume("false");
                    yield Boolean.FALSE;
                }
                case 'n' -> {
                    consume("null");
                    yield null;
                }
                default -> {
                    if (c == '-' || (c >= '0' && c <= '9')) {
                        yield parseNumber();
                    }
                    throw new IllegalArgumentException(
                            "unexpected char '" + c + "' at pos " + pos);
                }
            };
        }

        private void consume(String literal) {
            if (!src.startsWith(literal, pos)) {
                throw new IllegalArgumentException(
                        "expected '" + literal + "' at pos " + pos);
            }
            pos += literal.length();
        }

        private String parseNumber() {
            int start = pos;
            if (src.charAt(pos) == '-') {
                pos++;
            }
            while (pos < src.length()) {
                char c = src.charAt(pos);
                if ((c >= '0' && c <= '9')
                        || c == '.'
                        || c == 'e'
                        || c == 'E'
                        || c == '+'
                        || c == '-') {
                    pos++;
                } else {
                    break;
                }
            }
            return src.substring(start, pos);
        }

        private String parseString() {
            expect('"');
            StringBuilder sb = new StringBuilder();
            while (pos < src.length()) {
                char c = src.charAt(pos++);
                if (c == '"') {
                    return sb.toString();
                }
                if (c == '\\') {
                    if (pos >= src.length()) {
                        throw new IllegalArgumentException("unterminated escape at pos " + pos);
                    }
                    char esc = src.charAt(pos++);
                    switch (esc) {
                        case '"' -> sb.append('"');
                        case '\\' -> sb.append('\\');
                        case '/' -> sb.append('/');
                        case 'b' -> sb.append('\b');
                        case 'f' -> sb.append('\f');
                        case 'n' -> sb.append('\n');
                        case 'r' -> sb.append('\r');
                        case 't' -> sb.append('\t');
                        case 'u' -> {
                            String hex = src.substring(pos, pos + 4);
                            pos += 4;
                            sb.append((char) Integer.parseInt(hex, 16));
                        }
                        default -> throw new IllegalArgumentException(
                                "invalid JSON escape \\" + esc);
                    }
                } else {
                    sb.append(c);
                }
            }
            throw new IllegalArgumentException("unterminated JSON string");
        }

        private List<Object> parseArray() {
            expect('[');
            List<Object> list = new ArrayList<>();
            skipWs();
            if (peek() == ']') {
                pos++;
                return list;
            }
            while (true) {
                list.add(parseValue());
                skipWs();
                char c = peek();
                if (c == ',') {
                    pos++;
                } else if (c == ']') {
                    pos++;
                    return list;
                } else {
                    throw new IllegalArgumentException(
                            "expected ',' or ']' in array at pos " + pos);
                }
            }
        }

        private Map<String, Object> parseObject() {
            expect('{');
            Map<String, Object> map = new TreeMap<>();
            skipWs();
            if (peek() == '}') {
                pos++;
                return map;
            }
            while (true) {
                skipWs();
                String key = parseString();
                expect(':');
                Object val = parseValue();
                map.put(key, val);
                skipWs();
                char c = peek();
                if (c == ',') {
                    pos++;
                } else if (c == '}') {
                    pos++;
                    return map;
                } else {
                    throw new IllegalArgumentException(
                            "expected ',' or '}' in object at pos " + pos);
                }
            }
        }
    }
}
