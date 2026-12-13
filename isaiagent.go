// Package isaiagent detects whether the current process is being invoked by an
// AI coding agent and identifies which one.
//
// Detection order:
//  1. The standard AI_AGENT (agentsmd/agents.md#136), then the legacy AGENT,
//     when their value names a known agent.
//  2. Tool-specific environment variables (CLAUDECODE, CURSOR_AGENT, ...).
//  3. Filesystem signals (e.g. /opt/.devin).
//  4. An unknown AI_AGENT name, or a bare true AI_AGENT/AGENT value (e.g.
//     AGENT=1), as a last resort, resolving to AgentUnknown. An unknown AGENT
//     name is ignored because the variable name is too generic to trust.
//
// Blank generic values and the trimmed, case-insensitive values 0, false, no,
// and off are ignored. They do not disable other detection rules.
//
// Markers provide cooperative attribution and can be inherited. A match does
// not prove that a model initiated a particular command, and no match does not
// prove a human caller.
package isaiagent

import (
	"fmt"
	"os"
	"os/exec"
	"strconv"
	"strings"
)

// SignalKind classifies how a matched signal contributed to a DetectionReport.
type SignalKind string

const (
	// SignalKindGeneric marks a known agent identity asserted via AI_AGENT or AGENT.
	SignalKindGeneric SignalKind = "generic"
	// SignalKindRefinement marks a refinement marker (e.g. CLAUDE_CODE_IS_COWORK
	// refining AgentClaudeCode to AgentCowork).
	SignalKindRefinement SignalKind = "refinement"
	// SignalKindToolEnv marks a tool-specific environment variable or compound rule.
	SignalKindToolEnv SignalKind = "tool_env"
	// SignalKindFile marks a filesystem marker check (e.g. /opt/.devin).
	SignalKindFile SignalKind = "file"
	// SignalKindGenericFallback marks a fallback generic signal (AGENT=1,
	// AI_AGENT=true, or an unrecognized AI_AGENT name).
	SignalKindGenericFallback SignalKind = "generic_fallback"
)

// SignalType identifies whether a Signal came from an environment variable or a file.
type SignalType string

const (
	// SignalTypeEnv indicates an environment variable signal.
	SignalTypeEnv SignalType = "env"
	// SignalTypeFile indicates a filesystem marker signal.
	SignalTypeFile SignalType = "file"
)

// Signal describes what triggered detection.
type Signal struct {
	// Type is SignalTypeEnv or SignalTypeFile.
	Type SignalType
	// Name is the environment variable name when Type is SignalTypeEnv.
	Name string
	// Value is the observed environment variable value when Type is SignalTypeEnv.
	Value string
	// Path is the filesystem path when Type is SignalTypeFile.
	Path string
}

// String formats the signal as "env NAME=VALUE" or "file PATH".
func (s Signal) String() string {
	switch s.Type {
	case SignalTypeEnv:
		return "env " + s.Name + "=" + s.Value
	case SignalTypeFile:
		return "file " + s.Path
	default:
		return ""
	}
}

// Agent represents a detected AI coding agent and the signal that revealed it.
type Agent struct {
	// ID is the canonical identifier for the detected agent.
	ID AgentID
	// Name is the human-readable display name for the detected agent (e.g. "Claude Code").
	Name string
	// Signal is the primary environment variable or filesystem signal that triggered detection.
	Signal Signal
	// SessionID is an opaque correlation ID for the detected harness, or empty
	// when no supported session ID source is present. All supported session ID
	// rules require non-empty/non-blank values, so an empty string always means absent.
	SessionID string
	// Traceparent is the raw W3C Trace Context TRACEPARENT value from the
	// environment, or empty when absent or blank. It may be inherited and does
	// not establish agent identity.
	Traceparent string
}

// IsKnown reports whether this agent has a specific known identity (i.e. not AgentUnknown).
func (a Agent) IsKnown() bool {
	return a.ID.IsKnown()
}

// Is reports whether this agent's ID matches id.
func (a Agent) Is(id AgentID) bool {
	return a.ID == id
}

// ScopedSessionID returns the session ID namespaced with the canonical agent
// slug ("<slug>:<session_id>"), avoiding collisions across harnesses.
func (a Agent) ScopedSessionID() (string, bool) {
	if a.SessionID == "" {
		return "", false
	}
	return string(a.ID) + ":" + a.SessionID, true
}

// TraceID returns the 32-hex-digit trace-id extracted from Traceparent, or
// ("", false) when Traceparent is absent or malformed.
func (a Agent) TraceID() (string, bool) {
	tp, ok := parseTraceparent(a.Traceparent)
	if !ok {
		return "", false
	}
	return tp.traceID, true
}

// ParentID returns the 16-hex-digit parent-id (span-id) extracted from
// Traceparent, or ("", false) when Traceparent is absent or malformed.
func (a Agent) ParentID() (string, bool) {
	tp, ok := parseTraceparent(a.Traceparent)
	if !ok {
		return "", false
	}
	return tp.parentID, true
}

// TraceSampled reports whether the W3C Trace Context sampled flag (bit 0 of
// trace-flags) is set in Traceparent, or (false, false) when Traceparent is
// absent or malformed.
func (a Agent) TraceSampled() (bool, bool) {
	tp, ok := parseTraceparent(a.Traceparent)
	if !ok {
		return false, false
	}
	return tp.flags&0x01 != 0, true
}

// MatchedSignal is a single matching signal captured during Explain.
type MatchedSignal struct {
	// Agent is the agent identified by this signal.
	Agent AgentID
	// Signal is the matched environment variable or file signal.
	Signal Signal
	// Kind is the role of this signal in the detection precedence hierarchy.
	Kind SignalKind
}

// IgnoredSignal describes a notable inspected environment variable that did not
// establish identity (e.g. falsy AGENT=false, unknown legacy AGENT, or an
// incomplete compound rule).
type IgnoredSignal struct {
	// Name is the environment variable name.
	Name string
	// Value is the observed environment variable value.
	Value string
	// Reason is a short explanation of why the signal was ignored.
	Reason string
}

// DetectionReport is the full diagnostic output returned by Explain.
type DetectionReport struct {
	// Primary is the winning agent (identical to Detect), or nil when none matched.
	Primary *Agent
	// Matches contains all distinct agents detected in priority order, starting
	// with Primary when present.
	Matches []Agent
	// Signals contains every individual signal that matched, in evaluation order,
	// including refinements and secondary signals.
	Signals []MatchedSignal
	// Ignored contains notable inspected environment variables that were ignored.
	Ignored []IgnoredSignal
}

// ParseAgentIDError is returned by ParseAgentID when the input does not match
// any canonical agent slug, alias, or "unknown".
type ParseAgentIDError struct {
	Input string
}

// Error implements the error interface.
func (e *ParseAgentIDError) Error() string {
	return fmt.Sprintf("unknown AI agent identifier '%s'", e.Input)
}

// String returns the canonical slug for this AgentID.
func (id AgentID) String() string {
	return string(id)
}

// Name returns the human-readable display name for this agent (e.g. "Claude Code").
func (id AgentID) Name() string {
	if meta, ok := agentMeta[id]; ok {
		return meta.name
	}
	return unknownAgentName
}

// Aliases returns all generic AI_AGENT / AGENT names accepted for this agent,
// starting with its canonical slug. It returns a fresh copy so callers cannot
// mutate internal tables.
func (id AgentID) Aliases() []string {
	meta, ok := agentMeta[id]
	if !ok || len(meta.aliases) == 0 {
		return []string{}
	}
	out := make([]string, len(meta.aliases))
	copy(out, meta.aliases)
	return out
}

// IsKnown reports whether this AgentID identifies a specific known agent
// (i.e. is not AgentUnknown).
func (id AgentID) IsKnown() bool {
	_, ok := agentMeta[id]
	return ok
}

// HasSessionIDSupport reports whether this agent has at least one supported
// subprocess session_id environment variable rule.
func (id AgentID) HasSessionIDSupport() bool {
	meta, ok := agentMeta[id]
	return ok && len(meta.sessionRules) > 0
}

// AllAgentIDs returns a fresh slice of all known AgentIDs in specification
// order, excluding AgentUnknown.
func AllAgentIDs() []AgentID {
	out := make([]AgentID, len(allKnownAgents))
	copy(out, allKnownAgents)
	return out
}

// ParseAgentID parses a canonical slug, known alias, or "unknown"
// (case-insensitive, trimmed) into an AgentID.
func ParseAgentID(s string) (AgentID, error) {
	trimmed := strings.TrimSpace(s)
	if equalFoldASCII(trimmed, string(AgentUnknown)) {
		return AgentUnknown, nil
	}
	if id := classifyAgentValue(trimmed); id.IsKnown() {
		return id, nil
	}
	return "", &ParseAgentIDError{Input: s}
}

// AgentIDFromGenericEnv classifies a generic AI_AGENT / AGENT-style value
// (including @version and _<digit>... suffixes), returning (id, true) when it
// names a known agent and ("", false) otherwise.
func AgentIDFromGenericEnv(value string) (AgentID, bool) {
	id := classifyGenericValue(value)
	if id.IsKnown() {
		return id, true
	}
	return "", false
}

// EnvLookup looks up an environment variable by name, matching os.LookupEnv.
type EnvLookup func(name string) (string, bool)

// FileExistsFunc checks whether a filesystem marker path exists.
type FileExistsFunc func(path string) bool

// Detector inspects an environment and optional filesystem for AI agent signals.
type Detector struct {
	lookup     EnvLookup
	fileExists FileExistsFunc
}

// ProcessDetector returns a Detector inspecting the live process environment
// and filesystem.
func ProcessDetector() *Detector {
	return &Detector{
		lookup:     os.LookupEnv,
		fileExists: defaultFileExists,
	}
}

// FromEnv returns a Detector backed by env with filesystem checks disabled.
func FromEnv(env map[string]string) *Detector {
	return &Detector{
		lookup: func(name string) (string, bool) {
			v, ok := env[name]
			return v, ok
		},
		fileExists: noFileExists,
	}
}

// FromLookup returns a Detector backed by lookup with filesystem checks disabled.
func FromLookup(lookup EnvLookup) *Detector {
	if lookup == nil {
		lookup = emptyEnvLookup
	}
	return &Detector{
		lookup:     lookup,
		fileExists: noFileExists,
	}
}

// NoFilesystem returns a shallow copy of d with all filesystem marker checks disabled.
func (d *Detector) NoFilesystem() *Detector {
	return &Detector{
		lookup:     d.envLookup(),
		fileExists: noFileExists,
	}
}

// WithFileExists returns a shallow copy of d with the filesystem existence predicate replaced.
func (d *Detector) WithFileExists(fn FileExistsFunc) *Detector {
	if fn == nil {
		fn = noFileExists
	}
	return &Detector{
		lookup:     d.envLookup(),
		fileExists: fn,
	}
}

func (d *Detector) envLookup() EnvLookup {
	if d == nil || d.lookup == nil {
		return emptyEnvLookup
	}
	return d.lookup
}

func (d *Detector) fileCheck() FileExistsFunc {
	if d == nil || d.fileExists == nil {
		return noFileExists
	}
	return d.fileExists
}

// IsAIAgent reports whether any AI agent signal is present.
func (d *Detector) IsAIAgent() bool {
	env := d.envLookup()
	fileExists := d.fileCheck()

	for _, varName := range genericVars {
		if val, ok := genericValue(env, varName); ok {
			id := classifyGenericValue(val)
			if id.IsKnown() || varName == "AI_AGENT" || isTruthy(val) {
				return true
			}
		}
	}
	for _, rule := range rules {
		if rule.predicate.matches(env) {
			return true
		}
	}
	for _, fs := range fileSignals {
		if fileExists(fs.path) {
			return true
		}
	}
	return false
}

// Detect identifies the primary AI agent, if any.
func (d *Detector) Detect() (Agent, bool) {
	env := d.envLookup()
	fileExists := d.fileCheck()

	var genericFallback *Agent
	for _, varName := range genericVars {
		if val, ok := genericValue(env, varName); ok {
			id := classifyGenericValue(val)
			if !id.IsKnown() && varName == "AGENT" && !isTruthy(val) {
				continue
			}
			agent := buildAgent(id, envSignal(varName, val), env)
			if id.IsKnown() {
				return agent, true
			}
			if genericFallback == nil {
				a := agent
				genericFallback = &a
			}
		}
	}

	for _, rule := range rules {
		if name, val, ok := rule.predicate.read(env); ok {
			return buildAgent(rule.agent, envSignal(name, val), env), true
		}
	}

	for _, fs := range fileSignals {
		if fileExists(fs.path) {
			return buildAgent(fs.agent, fileSignal(fs.path), env), true
		}
	}

	if genericFallback != nil {
		return *genericFallback, true
	}
	return Agent{}, false
}

// DetectAll returns all distinct AI agents present, in priority order.
func (d *Detector) DetectAll() []Agent {
	return d.Explain().Matches
}

// Explain runs full diagnostic detection, including secondary signals and
// ignored near-miss environment variables.
func (d *Detector) Explain() DetectionReport {
	env := d.envLookup()
	fileExists := d.fileCheck()

	matches := []Agent{}
	signals := []MatchedSignal{}
	ignored := []IgnoredSignal{}

	type fallbackEntry struct {
		agent Agent
		sig   MatchedSignal
	}
	var fallbacks []fallbackEntry

	pushAgent := func(id AgentID, sig Signal, kind SignalKind) {
		refinedID, refVar, refVal, hasRef := refineAgent(id, env)
		refined := Agent{
			ID:          refinedID,
			Name:        refinedID.Name(),
			Signal:      sig,
			SessionID:   sessionIDFor(refinedID, env),
			Traceparent: nonblankValue(env, traceparentVar),
		}
		signals = append(signals, MatchedSignal{
			Agent:  id,
			Signal: sig,
			Kind:   kind,
		})
		if hasRef {
			signals = append(signals, MatchedSignal{
				Agent:  refinedID,
				Signal: envSignal(refVar, refVal),
				Kind:   SignalKindRefinement,
			})
		}
		exists := false
		for _, existing := range matches {
			if existing.ID == refined.ID {
				exists = true
				break
			}
		}
		if !exists {
			matches = append(matches, refined)
		}
	}

	// 1. Generic AI_AGENT / AGENT
	for _, varName := range genericVars {
		if raw, ok := env(varName); ok {
			if strings.TrimSpace(raw) == "" {
				ignored = append(ignored, IgnoredSignal{
					Name:   varName,
					Value:  raw,
					Reason: "blank generic value",
				})
				continue
			}
			if isFalsy(raw) {
				ignored = append(ignored, IgnoredSignal{
					Name:   varName,
					Value:  raw,
					Reason: "explicitly falsy generic value",
				})
				continue
			}
			id := classifyGenericValue(raw)
			if id.IsKnown() {
				pushAgent(id, envSignal(varName, raw), SignalKindGeneric)
			} else if varName == "AGENT" && !isTruthy(raw) {
				ignored = append(ignored, IgnoredSignal{
					Name:   varName,
					Value:  raw,
					Reason: "unrecognized legacy AGENT value",
				})
			} else {
				sig := envSignal(varName, raw)
				agent := buildAgent(AgentUnknown, sig, env)
				fallbacks = append(fallbacks, fallbackEntry{
					agent: agent,
					sig: MatchedSignal{
						Agent:  AgentUnknown,
						Signal: sig,
						Kind:   SignalKindGenericFallback,
					},
				})
			}
		}
	}

	// 2. Unified declarative rules
	for _, rule := range rules {
		if name, val, ok := rule.predicate.read(env); ok {
			pushAgent(rule.agent, envSignal(name, val), SignalKindToolEnv)
		}
	}

	// 3. Filesystem markers
	for _, fs := range fileSignals {
		if fileExists(fs.path) {
			pushAgent(fs.agent, fileSignal(fs.path), SignalKindFile)
		}
	}

	// 4. Generic fallbacks (only become primary when no specific rule matched)
	for _, fb := range fallbacks {
		signals = append(signals, fb.sig)
		if len(matches) == 0 {
			matches = append(matches, fb.agent)
		}
	}

	// 5. Helpful near-miss diagnostics for guarded / compound rules
	for _, nm := range nearMisses {
		if name, val, ok := nm.when.read(env); ok {
			if !nm.unless.matches(env) {
				ignored = append(ignored, IgnoredSignal{
					Name:   name,
					Value:  val,
					Reason: nm.reason,
				})
			}
		}
	}

	var primary *Agent
	if len(matches) > 0 {
		p := matches[0]
		primary = &p
	}

	return DetectionReport{
		Primary: primary,
		Matches: matches,
		Signals: signals,
		Ignored: ignored,
	}
}

// IsAIAgent reports whether the current process has any AI agent signal.
func IsAIAgent() bool {
	return ProcessDetector().IsAIAgent()
}

// Detect identifies the primary AI agent for the current process, if any.
func Detect() (Agent, bool) {
	return ProcessDetector().Detect()
}

// DetectAll returns all distinct AI agents present in the current process in
// priority order.
func DetectAll() []Agent {
	return ProcessDetector().DetectAll()
}

// Explain runs full diagnostic detection on the current process.
func Explain() DetectionReport {
	return ProcessDetector().Explain()
}

// DetectionEnvVars returns a fresh slice of all environment variable names
// consulted during detection (including generic vars, tool rules, session IDs,
// and TRACEPARENT).
func DetectionEnvVars() []string {
	out := make([]string, len(detectionEnvVars))
	copy(out, detectionEnvVars)
	return out
}

// ScrubEnvMap returns a new map copied from env with AI agent detection and
// session environment variables removed while preserving standard shell
// variables (PATH, HOME, USER, TMPDIR, etc.).
//
// Shared ambient variables such as PS1, PROMPT_COMMAND, PAGER,
// AWS_EXECUTION_ENV, and OR_APP_NAME are removed only when their value matches
// an agent signal.
func ScrubEnvMap(env map[string]string) map[string]string {
	out := make(map[string]string, len(env))
	for k, v := range env {
		out[k] = v
	}
	for _, varName := range detectionEnvVars {
		if !isSharedAmbientVar(varName) {
			delete(out, varName)
		}
	}
	lookup := func(name string) (string, bool) {
		v, ok := env[name]
		return v, ok
	}
	for _, cond := range scrubConditionalRemovals {
		if cond.predicate.matches(lookup) {
			delete(out, cond.name)
		}
	}
	return out
}

// ImpersonateEnvMap scrubs inherited AI agent markers from env (via ScrubEnvMap)
// and sets AI_AGENT to id's canonical slug.
func ImpersonateEnvMap(env map[string]string, id AgentID) map[string]string {
	out := ScrubEnvMap(env)
	out[genericVars[0]] = string(id)
	return out
}

// ScrubEnv returns a new slice of "KEY=VALUE" entries (matching os.Environ /
// exec.Cmd.Env) with AI agent detection and session environment variables
// removed while preserving standard shell variables.
func ScrubEnv(environ []string) []string {
	envMap := make(map[string]string, len(environ))
	for _, entry := range environ {
		if k, v, ok := strings.Cut(entry, "="); ok {
			envMap[k] = v
		}
	}

	remove := make(map[string]struct{}, len(detectionEnvVars))
	for _, varName := range detectionEnvVars {
		if !isSharedAmbientVar(varName) {
			remove[varName] = struct{}{}
		}
	}
	lookup := func(name string) (string, bool) {
		v, ok := envMap[name]
		return v, ok
	}
	for _, cond := range scrubConditionalRemovals {
		if cond.predicate.matches(lookup) {
			remove[cond.name] = struct{}{}
		}
	}

	out := make([]string, 0, len(environ))
	for _, entry := range environ {
		if k, _, ok := strings.Cut(entry, "="); ok {
			if _, drop := remove[k]; drop {
				continue
			}
		}
		out = append(out, entry)
	}
	return out
}

// ImpersonateEnv scrubs inherited AI agent markers from environ (via ScrubEnv)
// and appends AI_AGENT=<slug>.
func ImpersonateEnv(environ []string, id AgentID) []string {
	out := ScrubEnv(environ)
	return append(out, genericVars[0]+"="+string(id))
}

// ScrubCommand removes AI agent detection and session environment variables
// from cmd (using cmd.Env if non-nil, otherwise os.Environ()) and returns cmd.
func ScrubCommand(cmd *exec.Cmd) *exec.Cmd {
	if cmd == nil {
		return nil
	}
	base := cmd.Env
	if base == nil {
		base = os.Environ()
	}
	cmd.Env = ScrubEnv(base)
	return cmd
}

// ImpersonateCommand scrubs inherited AI agent markers from cmd (using cmd.Env
// if non-nil, otherwise os.Environ()), sets AI_AGENT to id's canonical slug,
// and returns cmd.
func ImpersonateCommand(cmd *exec.Cmd, id AgentID) *exec.Cmd {
	if cmd == nil {
		return nil
	}
	base := cmd.Env
	if base == nil {
		base = os.Environ()
	}
	cmd.Env = ImpersonateEnv(base, id)
	return cmd
}

// Internal types referenced by generated.go.

type predicateOp uint8

const (
	opNonempty predicateOp = iota
	opNonblank
	opExact
	opTrimmedExact
	opContains
	opAll
)

type envPredicate struct {
	op    predicateOp
	name  string
	value string
	all   []envPredicate
}

func predNonempty(name string) envPredicate {
	return envPredicate{op: opNonempty, name: name}
}

func predNonblank(name string) envPredicate {
	return envPredicate{op: opNonblank, name: name}
}

func predExact(name, value string) envPredicate {
	return envPredicate{op: opExact, name: name, value: value}
}

func predTrimmedExact(name, value string) envPredicate {
	return envPredicate{op: opTrimmedExact, name: name, value: value}
}

func predContains(name, value string) envPredicate {
	return envPredicate{op: opContains, name: name, value: value}
}

func predAll(preds ...envPredicate) envPredicate {
	return envPredicate{op: opAll, all: preds}
}

func (p envPredicate) read(env EnvLookup) (string, string, bool) {
	switch p.op {
	case opNonempty:
		if v, ok := env(p.name); ok && v != "" {
			return p.name, v, true
		}
		return "", "", false
	case opNonblank:
		if v, ok := env(p.name); ok && strings.TrimSpace(v) != "" {
			return p.name, v, true
		}
		return "", "", false
	case opExact:
		if v, ok := env(p.name); ok && v == p.value {
			return p.name, v, true
		}
		return "", "", false
	case opTrimmedExact:
		if v, ok := env(p.name); ok && v != "" && strings.TrimSpace(v) == p.value {
			return p.name, v, true
		}
		return "", "", false
	case opContains:
		if v, ok := env(p.name); ok && v != "" && strings.Contains(v, p.value) {
			return p.name, v, true
		}
		return "", "", false
	case opAll:
		if len(p.all) == 0 {
			return "", "", false
		}
		name, val, ok := p.all[0].read(env)
		if !ok {
			return "", "", false
		}
		for _, child := range p.all[1:] {
			if _, _, ok := child.read(env); !ok {
				return "", "", false
			}
		}
		return name, val, true
	default:
		return "", "", false
	}
}

func (p envPredicate) matches(env EnvLookup) bool {
	_, _, ok := p.read(env)
	return ok
}

type agentMetadata struct {
	name         string
	aliases      []string
	sessionRules []envPredicate
}

type detectionRule struct {
	predicate envPredicate
	agent     AgentID
}

type fileSignalRule struct {
	path  string
	agent AgentID
}

type refinementRule struct {
	from      AgentID
	to        AgentID
	predicate envPredicate
}

type nearMissRule struct {
	when   envPredicate
	unless envPredicate
	reason string
}

type scrubConditionalRemoval struct {
	name      string
	predicate envPredicate
}

// Internal helpers.

func emptyEnvLookup(string) (string, bool) {
	return "", false
}

func noFileExists(string) bool {
	return false
}

func defaultFileExists(path string) bool {
	_, err := os.Stat(path)
	return err == nil
}

func envSignal(name, value string) Signal {
	return Signal{
		Type:  SignalTypeEnv,
		Name:  name,
		Value: value,
	}
}

func fileSignal(path string) Signal {
	return Signal{
		Type: SignalTypeFile,
		Path: path,
	}
}

func nonblankValue(env EnvLookup, name string) string {
	if v, ok := env(name); ok && strings.TrimSpace(v) != "" {
		return v
	}
	return ""
}

func genericValue(env EnvLookup, name string) (string, bool) {
	v, ok := env(name)
	if !ok || strings.TrimSpace(v) == "" || isFalsy(v) {
		return "", false
	}
	return v, true
}

func isFalsy(value string) bool {
	trimmed := strings.TrimSpace(value)
	for _, f := range falsyValues {
		if equalFoldASCII(trimmed, f) {
			return true
		}
	}
	return false
}

func isTruthy(value string) bool {
	trimmed := strings.TrimSpace(value)
	for _, t := range truthyValues {
		if equalFoldASCII(trimmed, t) {
			return true
		}
	}
	return false
}

func isSharedAmbientVar(name string) bool {
	for _, v := range sharedAmbientVars {
		if v == name {
			return true
		}
	}
	return false
}

func classifyAgentValue(value string) AgentID {
	key := toASCIILower(strings.TrimSpace(value))
	if id, ok := aliasMap[key]; ok {
		return id
	}
	return AgentUnknown
}

func classifyGenericValue(value string) AgentID {
	trimmed := strings.TrimSpace(value)
	if whole := classifyAgentValue(trimmed); whole.IsKnown() {
		return whole
	}

	base := trimmed
	if head, _, found := strings.Cut(trimmed, "@"); found {
		if byAt := classifyAgentValue(head); byAt.IsKnown() {
			return byAt
		}
		base = head
	}

	if head, tail, found := strings.Cut(base, "_"); found {
		if len(tail) > 0 && tail[0] >= '0' && tail[0] <= '9' {
			return classifyAgentValue(head)
		}
	}

	return AgentUnknown
}

func refineAgent(id AgentID, env EnvLookup) (AgentID, string, string, bool) {
	for _, ref := range refinements {
		if id == ref.from {
			if name, val, ok := ref.predicate.read(env); ok {
				return ref.to, name, val, true
			}
		}
	}
	return id, "", "", false
}

func sessionIDFor(id AgentID, env EnvLookup) string {
	meta, ok := agentMeta[id]
	if !ok {
		return ""
	}
	for _, rule := range meta.sessionRules {
		if _, val, ok := rule.read(env); ok {
			return val
		}
	}
	return ""
}

func buildAgent(id AgentID, sig Signal, env EnvLookup) Agent {
	refinedID, _, _, _ := refineAgent(id, env)
	return Agent{
		ID:          refinedID,
		Name:        refinedID.Name(),
		Signal:      sig,
		SessionID:   sessionIDFor(refinedID, env),
		Traceparent: nonblankValue(env, traceparentVar),
	}
}

type parsedTraceparent struct {
	traceID  string
	parentID string
	flags    byte
}

func parseTraceparent(raw string) (parsedTraceparent, bool) {
	if raw == "" {
		return parsedTraceparent{}, false
	}
	// W3C Trace Context: version "-" trace-id "-" parent-id "-" trace-flags
	// (future versions != "00" may append additional "-" delimited fields).
	parts := strings.Split(raw, "-")
	if len(parts) < 4 {
		return parsedTraceparent{}, false
	}
	version, traceID, parentID, flagsStr := parts[0], parts[1], parts[2], parts[3]
	if version == "00" && len(parts) > 4 {
		return parsedTraceparent{}, false
	}
	if !isLowerHex(version, 2) || version == "ff" ||
		!isLowerHex(traceID, 32) || isAllZero(traceID) ||
		!isLowerHex(parentID, 16) || isAllZero(parentID) ||
		!isLowerHex(flagsStr, 2) {
		return parsedTraceparent{}, false
	}
	flags, err := strconv.ParseUint(flagsStr, 16, 8)
	if err != nil {
		return parsedTraceparent{}, false
	}
	return parsedTraceparent{
		traceID:  traceID,
		parentID: parentID,
		flags:    byte(flags),
	}, true
}

func isLowerHex(s string, expectedLen int) bool {
	if len(s) != expectedLen {
		return false
	}
	for i := 0; i < len(s); i++ {
		b := s[i]
		if !((b >= '0' && b <= '9') || (b >= 'a' && b <= 'f')) {
			return false
		}
	}
	return true
}

func isAllZero(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] != '0' {
			return false
		}
	}
	return true
}

func toASCIILower(s string) string {
	hasUpper := false
	for i := 0; i < len(s); i++ {
		if s[i] >= 'A' && s[i] <= 'Z' {
			hasUpper = true
			break
		}
	}
	if !hasUpper {
		return s
	}
	buf := make([]byte, len(s))
	for i := 0; i < len(s); i++ {
		b := s[i]
		if b >= 'A' && b <= 'Z' {
			b += 'a' - 'A'
		}
		buf[i] = b
	}
	return string(buf)
}

func equalFoldASCII(a, b string) bool {
	if len(a) != len(b) {
		return false
	}
	for i := 0; i < len(a); i++ {
		ca, cb := a[i], b[i]
		if ca >= 'A' && ca <= 'Z' {
			ca += 'a' - 'A'
		}
		if cb >= 'A' && cb <= 'Z' {
			cb += 'a' - 'A'
		}
		if ca != cb {
			return false
		}
	}
	return true
}
