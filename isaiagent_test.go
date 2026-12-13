package isaiagent_test

import (
	"errors"
	"os/exec"
	"reflect"
	"slices"
	"strings"
	"testing"

	isaiagent "github.com/sdairs/is-ai-agent"
)

func TestAllAgentIDsAndMetadata(t *testing.T) {
	all := isaiagent.AllAgentIDs()
	if len(all) != 79 {
		t.Fatalf("expected 79 known agents, got %d", len(all))
	}

	seen := make(map[isaiagent.AgentID]bool, len(all))
	for _, id := range all {
		if seen[id] {
			t.Fatalf("duplicate agent id in AllAgentIDs: %q", id)
		}
		seen[id] = true

		if !id.IsKnown() {
			t.Errorf("agent %q should be known", id)
		}
		if id == isaiagent.AgentUnknown {
			t.Errorf("AllAgentIDs should not include AgentUnknown")
		}
		if id.Name() == "" {
			t.Errorf("agent %q has empty Name()", id)
		}
		aliases := id.Aliases()
		if len(aliases) == 0 || aliases[0] != id.String() {
			t.Errorf("agent %q Aliases() = %v, want first element %q", id, aliases, id.String())
		}

		// Round-trip every canonical slug and alias through ParseAgentID and AgentIDFromGenericEnv.
		for _, alias := range aliases {
			parsed, err := isaiagent.ParseAgentID(alias)
			if err != nil {
				t.Errorf("ParseAgentID(%q) failed: %v", alias, err)
			}
			if parsed != id {
				t.Errorf("ParseAgentID(%q) = %q, want %q", alias, parsed, id)
			}
			fromGeneric, ok := isaiagent.AgentIDFromGenericEnv(alias)
			if !ok || fromGeneric != id {
				t.Errorf("AgentIDFromGenericEnv(%q) = (%q, %v), want (%q, true)", alias, fromGeneric, ok, id)
			}
		}
	}

	// Returned slices must be fresh copies so mutation does not corrupt internals.
	all[0] = isaiagent.AgentUnknown
	if isaiagent.AllAgentIDs()[0] == isaiagent.AgentUnknown {
		t.Fatal("mutating AllAgentIDs() return slice corrupted internal table")
	}

	aliases := isaiagent.AgentClaudeCode.Aliases()
	aliases[0] = "corrupted"
	if isaiagent.AgentClaudeCode.Aliases()[0] != "claude-code" {
		t.Fatal("mutating Aliases() return slice corrupted internal table")
	}

	vars := isaiagent.DetectionEnvVars()
	if len(vars) == 0 {
		t.Fatal("DetectionEnvVars() returned empty slice")
	}
	origFirst := vars[0]
	vars[0] = "CORRUPTED"
	if isaiagent.DetectionEnvVars()[0] != origFirst {
		t.Fatal("mutating DetectionEnvVars() return slice corrupted internal table")
	}
}

func TestUnknownAndArbitraryAgentID(t *testing.T) {
	if isaiagent.AgentUnknown.IsKnown() {
		t.Error("AgentUnknown.IsKnown() should be false")
	}
	if isaiagent.AgentUnknown.Name() != "AI agent" {
		t.Errorf("AgentUnknown.Name() = %q, want %q", isaiagent.AgentUnknown.Name(), "AI agent")
	}
	if len(isaiagent.AgentUnknown.Aliases()) != 0 {
		t.Errorf("AgentUnknown.Aliases() = %v, want empty", isaiagent.AgentUnknown.Aliases())
	}
	if isaiagent.AgentUnknown.HasSessionIDSupport() {
		t.Error("AgentUnknown.HasSessionIDSupport() should be false")
	}

	custom := isaiagent.AgentID("not-a-real-agent")
	if custom.IsKnown() {
		t.Error("custom AgentID.IsKnown() should be false")
	}
	if custom.Name() != "AI agent" {
		t.Errorf("custom AgentID.Name() = %q, want %q", custom.Name(), "AI agent")
	}
	if len(custom.Aliases()) != 0 {
		t.Errorf("custom AgentID.Aliases() = %v, want empty", custom.Aliases())
	}
	if custom.HasSessionIDSupport() {
		t.Error("custom AgentID.HasSessionIDSupport() should be false")
	}
}

func TestParseAgentID(t *testing.T) {
	cases := []struct {
		input string
		want  isaiagent.AgentID
		ok    bool
	}{
		{"claude-code", isaiagent.AgentClaudeCode, true},
		{"  Claude  ", isaiagent.AgentClaudeCode, true},
		{"CLAUDECODE", isaiagent.AgentClaudeCode, true},
		{"github_copilot_vscode_agent", isaiagent.AgentGitHubCopilot, true},
		{"unknown", isaiagent.AgentUnknown, true},
		{"  UNKNOWN ", isaiagent.AgentUnknown, true},
		{"goose@1.2.3", "", false},
		{"claude-code_2.1.0_cli", "", false},
		{"", "", false},
		{"not-an-agent", "", false},
	}

	for _, tc := range cases {
		got, err := isaiagent.ParseAgentID(tc.input)
		if tc.ok {
			if err != nil {
				t.Errorf("ParseAgentID(%q) unexpected error: %v", tc.input, err)
			}
			if got != tc.want {
				t.Errorf("ParseAgentID(%q) = %q, want %q", tc.input, got, tc.want)
			}
		} else {
			if err == nil {
				t.Errorf("ParseAgentID(%q) = %q, want error", tc.input, got)
				continue
			}
			var parseErr *isaiagent.ParseAgentIDError
			if !errors.As(err, &parseErr) {
				t.Errorf("ParseAgentID(%q) error type = %T, want *ParseAgentIDError", tc.input, err)
			} else if parseErr.Input != tc.input {
				t.Errorf("ParseAgentIDError.Input = %q, want %q", parseErr.Input, tc.input)
			}
			if !strings.Contains(err.Error(), tc.input) {
				t.Errorf("ParseAgentIDError.Error() = %q, expected to contain %q", err.Error(), tc.input)
			}
		}
	}
}

func TestAgentIDFromGenericEnv(t *testing.T) {
	cases := []struct {
		input string
		want  isaiagent.AgentID
		ok    bool
	}{
		{"claude-code", isaiagent.AgentClaudeCode, true},
		{"  Claude-Code  ", isaiagent.AgentClaudeCode, true},
		{"goose@1.2.3", isaiagent.AgentGoose, true},
		{"claude-code @1.2.3", isaiagent.AgentClaudeCode, true},
		{"devin_3000-11-1_agent", isaiagent.AgentDevin, true},
		{"github_copilot_vscode_agent", isaiagent.AgentGitHubCopilot, true},
		{"github_copilot_vscode_agent@1.2.3", isaiagent.AgentGitHubCopilot, true},
		{"pi_worker_1", "", false},
		{"grok_build", "", false},
		{"unknown", "", false},
		{"1", "", false},
		{"", "", false},
	}

	for _, tc := range cases {
		got, ok := isaiagent.AgentIDFromGenericEnv(tc.input)
		if ok != tc.ok || got != tc.want {
			t.Errorf("AgentIDFromGenericEnv(%q) = (%q, %v), want (%q, %v)", tc.input, got, ok, tc.want, tc.ok)
		}
	}
}

func TestSignalString(t *testing.T) {
	envSig := isaiagent.Signal{
		Type:  isaiagent.SignalTypeEnv,
		Name:  "CLAUDECODE",
		Value: "1",
	}
	if got := envSig.String(); got != "env CLAUDECODE=1" {
		t.Errorf("envSig.String() = %q, want %q", got, "env CLAUDECODE=1")
	}

	fileSig := isaiagent.Signal{
		Type: isaiagent.SignalTypeFile,
		Path: "/opt/.devin",
	}
	if got := fileSig.String(); got != "file /opt/.devin" {
		t.Errorf("fileSig.String() = %q, want %q", got, "file /opt/.devin")
	}
}

func TestDetectorDetectionAndRefinement(t *testing.T) {
	t.Run("nil env and lookup are safe", func(t *testing.T) {
		if isaiagent.FromEnv(nil).IsAIAgent() {
			t.Error("FromEnv(nil) should not detect an agent")
		}
		if _, ok := isaiagent.FromLookup(nil).Detect(); ok {
			t.Error("FromLookup(nil) should not detect an agent")
		}
	})

	t.Run("FromLookup works", func(t *testing.T) {
		d := isaiagent.FromLookup(func(name string) (string, bool) {
			if name == "CLAUDECODE" {
				return "1", true
			}
			if name == "CLAUDE_CODE_SESSION_ID" {
				return "sess-42", true
			}
			return "", false
		})
		agent, ok := d.Detect()
		if !ok {
			t.Fatal("expected detection")
		}
		if !agent.Is(isaiagent.AgentClaudeCode) || !agent.IsKnown() {
			t.Fatalf("got agent %+v, want ClaudeCode", agent)
		}
		if agent.SessionID != "sess-42" {
			t.Errorf("SessionID = %q, want %q", agent.SessionID, "sess-42")
		}
		scoped, ok := agent.ScopedSessionID()
		if !ok || scoped != "claude-code:sess-42" {
			t.Errorf("ScopedSessionID() = (%q, %v), want (%q, true)", scoped, ok, "claude-code:sess-42")
		}
	})

	t.Run("Cowork refinement records both signals and deduplicates matches", func(t *testing.T) {
		env := map[string]string{
			"AI_AGENT":              "claude-code_2-1-201_agent",
			"CLAUDECODE":            "1",
			"CLAUDE_CODE_IS_COWORK": "1",
		}
		report := isaiagent.FromEnv(env).Explain()
		if report.Primary == nil || report.Primary.ID != isaiagent.AgentCowork {
			t.Fatalf("Primary = %+v, want Cowork", report.Primary)
		}
		if len(report.Matches) != 1 || report.Matches[0].ID != isaiagent.AgentCowork {
			t.Fatalf("Matches = %+v, want single deduplicated Cowork", report.Matches)
		}
		if len(report.Signals) < 4 {
			t.Fatalf("expected at least 4 signals (generic + refinement + tool_env + refinement), got %d: %+v", len(report.Signals), report.Signals)
		}
		if report.Signals[0].Agent != isaiagent.AgentClaudeCode || report.Signals[0].Kind != isaiagent.SignalKindGeneric {
			t.Errorf("Signals[0] = %+v, want ClaudeCode generic", report.Signals[0])
		}
		if report.Signals[1].Agent != isaiagent.AgentCowork || report.Signals[1].Kind != isaiagent.SignalKindRefinement {
			t.Errorf("Signals[1] = %+v, want Cowork refinement", report.Signals[1])
		}
	})

	t.Run("dual fallbacks both appear in Signals with one match", func(t *testing.T) {
		env := map[string]string{
			"AI_AGENT": "custom-internal-agent",
			"AGENT":    "1",
		}
		report := isaiagent.FromEnv(env).Explain()
		if report.Primary == nil || report.Primary.ID != isaiagent.AgentUnknown {
			t.Fatalf("Primary = %+v, want AgentUnknown", report.Primary)
		}
		if report.Primary.IsKnown() {
			t.Error("Primary.IsKnown() should be false")
		}
		if len(report.Matches) != 1 {
			t.Fatalf("len(Matches) = %d, want 1", len(report.Matches))
		}
		if len(report.Signals) != 2 {
			t.Fatalf("len(Signals) = %d, want 2", len(report.Signals))
		}
		if report.Signals[0].Signal.Name != "AI_AGENT" || report.Signals[1].Signal.Name != "AGENT" {
			t.Errorf("unexpected fallback signals: %+v", report.Signals)
		}
	})

	t.Run("WithFileExists and NoFilesystem do not mutate base detector", func(t *testing.T) {
		base := isaiagent.FromEnv(map[string]string{})
		withFile := base.WithFileExists(func(p string) bool { return p == "/opt/.devin" })
		noFS := withFile.NoFilesystem()

		if base.IsAIAgent() {
			t.Error("base detector should not see file signal")
		}
		agent, ok := withFile.Detect()
		if !ok || agent.ID != isaiagent.AgentDevin || agent.Signal.Type != isaiagent.SignalTypeFile || agent.Signal.Path != "/opt/.devin" {
			t.Errorf("withFile.Detect() = (%+v, %v), want Devin file signal", agent, ok)
		}
		if noFS.IsAIAgent() {
			t.Error("noFS detector should not see file signal")
		}
		if !withFile.IsAIAgent() {
			t.Error("NoFilesystem mutated withFile")
		}
	})
}

func TestTraceparentParsing(t *testing.T) {
	valid := "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
	agent, ok := isaiagent.FromEnv(map[string]string{
		"CLAUDECODE":  "1",
		"TRACEPARENT": valid,
	}).Detect()
	if !ok {
		t.Fatal("expected detection")
	}
	if agent.Traceparent != valid {
		t.Errorf("Traceparent = %q, want %q", agent.Traceparent, valid)
	}
	if tid, ok := agent.TraceID(); !ok || tid != "0af7651916cd43dd8448eb211c80319c" {
		t.Errorf("TraceID() = (%q, %v)", tid, ok)
	}
	if pid, ok := agent.ParentID(); !ok || pid != "b7ad6b7169203331" {
		t.Errorf("ParentID() = (%q, %v)", pid, ok)
	}
	if sampled, ok := agent.TraceSampled(); !ok || !sampled {
		t.Errorf("TraceSampled() = (%v, %v), want (true, true)", sampled, ok)
	}

	// Future version with extra fields and unsampled flag.
	future := "01-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-00-extra"
	agent, _ = isaiagent.FromEnv(map[string]string{
		"CLAUDECODE":  "1",
		"TRACEPARENT": future,
	}).Detect()
	if sampled, ok := agent.TraceSampled(); !ok || sampled {
		t.Errorf("future TraceSampled() = (%v, %v), want (false, true)", sampled, ok)
	}

	// Blank traceparent is omitted.
	agent, _ = isaiagent.FromEnv(map[string]string{
		"CLAUDECODE":  "1",
		"TRACEPARENT": "   \t ",
	}).Detect()
	if agent.Traceparent != "" {
		t.Errorf("blank Traceparent = %q, want empty", agent.Traceparent)
	}

	// Malformed traceparents preserve raw Traceparent but fail parsed accessors.
	malformed := []string{
		"garbage",
		"00-tooshort-b7ad6b7169203331-01",
		"00-00000000000000000000000000000000-b7ad6b7169203331-01",
		"00-0af7651916cd43dd8448eb211c80319g-b7ad6b7169203331-01",
		"00-0AF7651916CD43DD8448EB211C80319C-b7ad6b7169203331-01",
		"ff-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
		"00-0af7651916cd43dd8448eb211c80319c-0000000000000000-01",
		"00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-ZZ",
		"00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01-extra",
	}
	for _, bad := range malformed {
		agent, _ = isaiagent.FromEnv(map[string]string{
			"CLAUDECODE":  "1",
			"TRACEPARENT": bad,
		}).Detect()
		if agent.Traceparent != bad {
			t.Errorf("raw Traceparent = %q, want %q", agent.Traceparent, bad)
		}
		if _, ok := agent.TraceID(); ok {
			t.Errorf("TraceID() succeeded for malformed %q", bad)
		}
		if _, ok := agent.ParentID(); ok {
			t.Errorf("ParentID() succeeded for malformed %q", bad)
		}
		if _, ok := agent.TraceSampled(); ok {
			t.Errorf("TraceSampled() succeeded for malformed %q", bad)
		}
	}
}

func TestScrubAndImpersonateHelpers(t *testing.T) {
	t.Run("ScrubEnvMap and ImpersonateEnvMap are pure and handle ambient vars", func(t *testing.T) {
		orig := map[string]string{
			"PATH":                   "/usr/bin",
			"HOME":                   "/home/dev",
			"CLAUDECODE":             "1",
			"CLAUDE_CODE_SESSION_ID": "sess-1",
			"TRACEPARENT":            "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
			"PAGER":                  "head -n 10000 | cat",
			"AWS_EXECUTION_ENV":      "AWS_Lambda_nodejs22.x",
			"PS1":                    "$ ",
			"OR_APP_NAME":            "Aider",
		}
		origCopy := make(map[string]string, len(orig))
		for k, v := range orig {
			origCopy[k] = v
		}

		scrubbed := isaiagent.ScrubEnvMap(orig)
		if !reflect.DeepEqual(orig, origCopy) {
			t.Fatal("ScrubEnvMap mutated its input map")
		}
		wantScrubbed := map[string]string{
			"PATH":              "/usr/bin",
			"HOME":              "/home/dev",
			"AWS_EXECUTION_ENV": "AWS_Lambda_nodejs22.x",
			"PS1":               "$ ",
		}
		if !reflect.DeepEqual(scrubbed, wantScrubbed) {
			t.Errorf("ScrubEnvMap() = %v, want %v", scrubbed, wantScrubbed)
		}
		if isaiagent.FromEnv(scrubbed).IsAIAgent() {
			t.Error("scrubbed env should not detect as an AI agent")
		}

		imp := isaiagent.ImpersonateEnvMap(orig, isaiagent.AgentCursor)
		if imp["AI_AGENT"] != "cursor" {
			t.Errorf("ImpersonateEnvMap AI_AGENT = %q, want %q", imp["AI_AGENT"], "cursor")
		}
		agent, ok := isaiagent.FromEnv(imp).Detect()
		if !ok || agent.ID != isaiagent.AgentCursor {
			t.Errorf("FromEnv(imp).Detect() = (%+v, %v), want Cursor", agent, ok)
		}
	})

	t.Run("ScrubEnv and ImpersonateEnv work on KEY=VALUE slices", func(t *testing.T) {
		environ := []string{
			"PATH=/usr/bin",
			"CLAUDECODE=1",
			"PAGER=less",
			"PAGER=",
			"PS1=###PS1JSON###{}###PS1END###",
			"HOME=/home/dev",
		}
		scrubbed := isaiagent.ScrubEnv(environ)
		// Last PAGER= is empty string so PAGER is conditionally removed; PS1 matches OpenHands so removed.
		want := []string{
			"PATH=/usr/bin",
			"HOME=/home/dev",
		}
		if !slices.Equal(scrubbed, want) {
			t.Errorf("ScrubEnv() = %v, want %v", scrubbed, want)
		}

		imp := isaiagent.ImpersonateEnv(environ, isaiagent.AgentGoose)
		wantImp := []string{
			"PATH=/usr/bin",
			"HOME=/home/dev",
			"AI_AGENT=goose",
		}
		if !slices.Equal(imp, wantImp) {
			t.Errorf("ImpersonateEnv() = %v, want %v", imp, wantImp)
		}
	})

	t.Run("ScrubCommand and ImpersonateCommand with explicit cmd.Env", func(t *testing.T) {
		cmd := exec.Command("true")
		cmd.Env = []string{"PATH=/usr/bin", "CLAUDECODE=1", "AGENT=goose"}
		got := isaiagent.ScrubCommand(cmd)
		if got != cmd {
			t.Fatal("ScrubCommand should return the same *exec.Cmd")
		}
		if !slices.Equal(cmd.Env, []string{"PATH=/usr/bin"}) {
			t.Errorf("ScrubCommand cmd.Env = %v, want [PATH=/usr/bin]", cmd.Env)
		}

		cmd2 := exec.Command("true")
		cmd2.Env = []string{"PATH=/usr/bin", "CLAUDECODE=1"}
		got2 := isaiagent.ImpersonateCommand(cmd2, isaiagent.AgentCodex)
		if got2 != cmd2 {
			t.Fatal("ImpersonateCommand should return the same *exec.Cmd")
		}
		if !slices.Equal(cmd2.Env, []string{"PATH=/usr/bin", "AI_AGENT=codex"}) {
			t.Errorf("ImpersonateCommand cmd.Env = %v, want [PATH=/usr/bin AI_AGENT=codex]", cmd2.Env)
		}

		if isaiagent.ScrubCommand(nil) != nil {
			t.Error("ScrubCommand(nil) should return nil")
		}
		if isaiagent.ImpersonateCommand(nil, isaiagent.AgentCodex) != nil {
			t.Error("ImpersonateCommand(nil, ...) should return nil")
		}
	})

	t.Run("ScrubCommand and ImpersonateCommand with nil cmd.Env inherit and scrub os.Environ", func(t *testing.T) {
		t.Setenv("CLAUDECODE", "1")
		t.Setenv("IS_AI_AGENT_TEST_KEEP", "keep-me")

		cmd := isaiagent.ScrubCommand(exec.Command("true"))
		if cmd.Env == nil {
			t.Fatal("ScrubCommand should populate cmd.Env")
		}
		if slices.Contains(cmd.Env, "CLAUDECODE=1") {
			t.Error("ScrubCommand did not remove inherited CLAUDECODE")
		}
		if !slices.Contains(cmd.Env, "IS_AI_AGENT_TEST_KEEP=keep-me") {
			t.Error("ScrubCommand did not preserve standard env var")
		}

		cmd2 := isaiagent.ImpersonateCommand(exec.Command("true"), isaiagent.AgentAider)
		if slices.Contains(cmd2.Env, "CLAUDECODE=1") {
			t.Error("ImpersonateCommand did not remove inherited CLAUDECODE")
		}
		if !slices.Contains(cmd2.Env, "AI_AGENT=aider") {
			t.Error("ImpersonateCommand did not set AI_AGENT=aider")
		}
	})
}

func TestProcessDetectorAndTopLevelFunctions(t *testing.T) {
	t.Setenv("AI_AGENT", "goose")
	if !isaiagent.IsAIAgent() {
		t.Fatal("top-level IsAIAgent() should be true when AI_AGENT=goose")
	}
	agent, ok := isaiagent.Detect()
	if !ok || agent.ID != isaiagent.AgentGoose {
		t.Fatalf("top-level Detect() = (%+v, %v), want Goose", agent, ok)
	}
	all := isaiagent.DetectAll()
	if len(all) == 0 || all[0].ID != isaiagent.AgentGoose {
		t.Fatalf("top-level DetectAll() = %+v, want Goose first", all)
	}
	report := isaiagent.Explain()
	if report.Primary == nil || report.Primary.ID != isaiagent.AgentGoose {
		t.Fatalf("top-level Explain().Primary = %+v, want Goose", report.Primary)
	}
	// ProcessDetector().NoFilesystem() should still see process env.
	noFS, ok := isaiagent.ProcessDetector().NoFilesystem().Detect()
	if !ok || noFS.ID != isaiagent.AgentGoose {
		t.Fatalf("ProcessDetector().NoFilesystem().Detect() = (%+v, %v), want Goose", noFS, ok)
	}
}
