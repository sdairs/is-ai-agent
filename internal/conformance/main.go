// Command conformance runs the cross-language JSON conformance protocol for
// the Go implementation of is-ai-agent.
package main

import (
	"encoding/json"
	"fmt"
	"os"

	isaiagent "github.com/sdairs/is-ai-agent"
)

type request struct {
	ListAgents bool              `json:"list_agents"`
	Cases      []conformanceCase `json:"cases"`
}

type conformanceCase struct {
	ID          string            `json:"id"`
	Kind        string            `json:"kind"`
	Env         map[string]string `json:"env"`
	Files       []string          `json:"files"`
	Input       string            `json:"input"`
	Impersonate *string           `json:"impersonate"`
}

type response struct {
	Agents  []agentInfo `json:"agents"`
	Results []any       `json:"results"`
}

type agentInfo struct {
	ID           string   `json:"id"`
	Name         string   `json:"name"`
	Aliases      []string `json:"aliases"`
	HasSessionID bool     `json:"has_session_id"`
}

type envSignalJSON struct {
	Type  string `json:"type"`
	Name  string `json:"name"`
	Value string `json:"value"`
}

type fileSignalJSON struct {
	Type string `json:"type"`
	Path string `json:"path"`
}

type agentJSON struct {
	ID              string  `json:"id"`
	Name            string  `json:"name"`
	IsKnown         bool    `json:"is_known"`
	Signal          any     `json:"signal"`
	SessionID       *string `json:"session_id"`
	ScopedSessionID *string `json:"scoped_session_id"`
	Traceparent     *string `json:"traceparent"`
	TraceID         *string `json:"trace_id"`
	ParentID        *string `json:"parent_id"`
	TraceSampled    *bool   `json:"trace_sampled"`
}

type matchedSignalJSON struct {
	Agent  string `json:"agent"`
	Kind   string `json:"kind"`
	Signal any    `json:"signal"`
}

type ignoredSignalJSON struct {
	Name   string `json:"name"`
	Value  string `json:"value"`
	Reason string `json:"reason"`
}

type reportJSON struct {
	Primary *agentJSON          `json:"primary"`
	Matches []agentJSON         `json:"matches"`
	Signals []matchedSignalJSON `json:"signals"`
	Ignored []ignoredSignalJSON `json:"ignored"`
}

type explainResult struct {
	ID        string      `json:"id"`
	IsAIAgent bool        `json:"is_ai_agent"`
	Detect    *agentJSON  `json:"detect"`
	DetectAll []agentJSON `json:"detect_all"`
	Explain   reportJSON  `json:"explain"`
}

type parseAgentIDResult struct {
	ID      string  `json:"id"`
	OK      bool    `json:"ok"`
	AgentID *string `json:"agent_id"`
}

type fromGenericEnvResult struct {
	ID      string  `json:"id"`
	AgentID *string `json:"agent_id"`
}

type scrubEnvResult struct {
	ID  string            `json:"id"`
	Env map[string]string `json:"env"`
}

func signalToJSON(s isaiagent.Signal) any {
	switch s.Type {
	case isaiagent.SignalTypeEnv:
		return envSignalJSON{
			Type:  "env",
			Name:  s.Name,
			Value: s.Value,
		}
	case isaiagent.SignalTypeFile:
		return fileSignalJSON{
			Type: "file",
			Path: s.Path,
		}
	default:
		return map[string]string{"type": "unknown"}
	}
}

func optString(s string, ok bool) *string {
	if !ok {
		return nil
	}
	v := s
	return &v
}

func optBool(b bool, ok bool) *bool {
	if !ok {
		return nil
	}
	v := b
	return &v
}

func agentToJSON(a isaiagent.Agent) agentJSON {
	scoped, scopedOK := a.ScopedSessionID()
	traceID, traceIDOK := a.TraceID()
	parentID, parentIDOK := a.ParentID()
	sampled, sampledOK := a.TraceSampled()
	return agentJSON{
		ID:              a.ID.String(),
		Name:            a.Name,
		IsKnown:         a.IsKnown(),
		Signal:          signalToJSON(a.Signal),
		SessionID:       optString(a.SessionID, a.SessionID != ""),
		ScopedSessionID: optString(scoped, scopedOK),
		Traceparent:     optString(a.Traceparent, a.Traceparent != ""),
		TraceID:         optString(traceID, traceIDOK),
		ParentID:        optString(parentID, parentIDOK),
		TraceSampled:    optBool(sampled, sampledOK),
	}
}

func reportToJSON(r isaiagent.DetectionReport) reportJSON {
	var primary *agentJSON
	if r.Primary != nil {
		p := agentToJSON(*r.Primary)
		primary = &p
	}
	matches := make([]agentJSON, len(r.Matches))
	for i, m := range r.Matches {
		matches[i] = agentToJSON(m)
	}
	signals := make([]matchedSignalJSON, len(r.Signals))
	for i, s := range r.Signals {
		signals[i] = matchedSignalJSON{
			Agent:  s.Agent.String(),
			Kind:   string(s.Kind),
			Signal: signalToJSON(s.Signal),
		}
	}
	ignored := make([]ignoredSignalJSON, len(r.Ignored))
	for i, ig := range r.Ignored {
		ignored[i] = ignoredSignalJSON{
			Name:   ig.Name,
			Value:  ig.Value,
			Reason: ig.Reason,
		}
	}
	return reportJSON{
		Primary: primary,
		Matches: matches,
		Signals: signals,
		Ignored: ignored,
	}
}

func runCase(c conformanceCase) any {
	switch c.Kind {
	case "explain":
		files := make(map[string]struct{}, len(c.Files))
		for _, f := range c.Files {
			files[f] = struct{}{}
		}
		det := isaiagent.FromEnv(c.Env).WithFileExists(func(p string) bool {
			_, ok := files[p]
			return ok
		})
		isAgent := det.IsAIAgent()
		var detectPtr *agentJSON
		if a, ok := det.Detect(); ok {
			aj := agentToJSON(a)
			detectPtr = &aj
		}
		allAgents := det.DetectAll()
		detectAll := make([]agentJSON, len(allAgents))
		for i, a := range allAgents {
			detectAll[i] = agentToJSON(a)
		}
		report := det.Explain()
		return explainResult{
			ID:        c.ID,
			IsAIAgent: isAgent,
			Detect:    detectPtr,
			DetectAll: detectAll,
			Explain:   reportToJSON(report),
		}
	case "parse_agent_id":
		id, err := isaiagent.ParseAgentID(c.Input)
		if err != nil {
			return parseAgentIDResult{
				ID:      c.ID,
				OK:      false,
				AgentID: nil,
			}
		}
		s := id.String()
		return parseAgentIDResult{
			ID:      c.ID,
			OK:      true,
			AgentID: &s,
		}
	case "from_generic_env":
		id, ok := isaiagent.AgentIDFromGenericEnv(c.Input)
		return fromGenericEnvResult{
			ID:      c.ID,
			AgentID: optString(id.String(), ok),
		}
	case "scrub_env":
		var out map[string]string
		if c.Impersonate != nil {
			target, err := isaiagent.ParseAgentID(*c.Impersonate)
			if err != nil {
				panic(fmt.Sprintf("invalid impersonate slug %q: %v", *c.Impersonate, err))
			}
			out = isaiagent.ImpersonateEnvMap(c.Env, target)
		} else {
			out = isaiagent.ScrubEnvMap(c.Env)
		}
		return scrubEnvResult{
			ID:  c.ID,
			Env: out,
		}
	default:
		panic(fmt.Sprintf("unknown conformance case kind: %q", c.Kind))
	}
}

func renderAgents() []agentInfo {
	ids := isaiagent.AllAgentIDs()
	out := make([]agentInfo, len(ids))
	for i, id := range ids {
		out[i] = agentInfo{
			ID:           id.String(),
			Name:         id.Name(),
			Aliases:      id.Aliases(),
			HasSessionID: id.HasSessionIDSupport(),
		}
	}
	return out
}

func main() {
	var req request
	if err := json.NewDecoder(os.Stdin).Decode(&req); err != nil {
		fmt.Fprintf(os.Stderr, "failed to decode conformance input: %v\n", err)
		os.Exit(1)
	}

	agents := []agentInfo{}
	if req.ListAgents {
		agents = renderAgents()
	}

	results := make([]any, len(req.Cases))
	for i, c := range req.Cases {
		results[i] = runCase(c)
	}

	resp := response{
		Agents:  agents,
		Results: results,
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(resp); err != nil {
		fmt.Fprintf(os.Stderr, "failed to encode conformance output: %v\n", err)
		os.Exit(1)
	}
}
