#!/usr/bin/env python3
"""Run unmodified agent CLIs against a local scripted provider in Docker."""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import releases

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
HARNESS = json.loads((HERE / "harnesses.json").read_text())
GATEWAY_IMAGE = "python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
PROBE_BUILD_FILES = ["Cargo.toml", "Cargo.lock", "src/lib.rs", "src/generated.rs", "examples/detect.rs", "tests/harnesses/probe.rs"]
BUILD_FILES = [*PROBE_BUILD_FILES,
               "tests/harnesses/install.mjs", "tests/harnesses/Dockerfile", "tests/harnesses/entrypoint.mjs", "tests/harnesses/discover.mjs", "tests/harnesses/harnesses.json"]
MARKERS = {
    "PI_CODING_AGENT", "PI_SESSION_ID", "QWEN_CODE", "GEMINI_CLI",
    "QWEN_CODE_SESSION_ID", "OPENCODE", "OPENCODE_SESSION_ID", "OPENCODE_PID",
    "COPILOT_CLI", "COPILOT_AGENT", "COPILOT_AGENT_SESSION_ID", "CRUSH", "GOOSE_TERMINAL", "AGENT_SESSION_ID",
    "CLINE_ACTIVE", "CLINE_TASK_ID", "CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_SANDBOX",
    "CLAUDECODE", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_SESSION_ID", "DSH_SHELL", "DSH_SESSION_ID",
    "KILO", "OPENCLAW_SHELL", "HERMES_AGENT", "HERMES_SESSION_ID", "VTCODE", "JUNIE_SHIM_PATH",
    "MATTERHORN_SESSION_ID", "KIMI_CODE_SESSION_ID",
    "FREEHAND_SESSION", "DEEPAGENTS_CODE", "FX_SESSION_ID", "FX_BIN", "VIBE_SESSION",
    "OMPCODE", "OMP_BASH_SESSION", "PI_TOOL_CALL_ID", "LETTA_AGENT_ID", "LETTA_CONVERSATION_ID",
    "AUTOHAND_CLI", "MIMOCODE", "MIMOCODE_PID", "CODEWHALE_AGENT_PROJECT", "CODEWHALE_AGENT_THREAD_ID",
    "PS1", "PROMPT_COMMAND", "VECLI_SANDBOX", "VECLI_DIR", "IFLOW_CLI",
    "CODEBUDDY", "CODEBUDDY_SESSION_ID", "CODEBUDDY_PROJECT_DIR",
    "MAVIS_SESSION_TRANSFER_CLIENT", "__MAVIS_MCODE_TOOLS_BROKER_ENDPOINT",
    "GROK_AGENT", "GROK_SESSION_ID", "DROID_CLI", "FACTORY_SESSION_ID", "DROID_PROTECTED_PID",
    "ROO_CODE_TASK_ID", "ROO_ACTIVE", "ROO_CLI_RUNTIME", "APODEX_SESSION_ID",
}
SESSIONS = {
    "PI_SESSION_ID", "QWEN_CODE_SESSION_ID", "OPENCODE_SESSION_ID", "AGENT_SESSION_ID",
    "COPILOT_AGENT_SESSION_ID", "CLINE_TASK_ID", "CODEX_THREAD_ID", "CLAUDE_CODE_SESSION_ID",
    "DSH_SESSION_ID", "HERMES_SESSION_ID", "KIMI_CODE_SESSION_ID",
    "FX_SESSION_ID", "LETTA_CONVERSATION_ID", "CODEWHALE_AGENT_THREAD_ID",
    "CODEBUDDY_SESSION_ID", "GROK_SESSION_ID", "FACTORY_SESSION_ID", "ROO_CODE_TASK_ID",
    "APODEX_SESSION_ID",
}
EXECUTABLES = {
    "agent-probe", "node", "bash", "sh", "dash", "zsh", "python", "python3",
    "goose", "cline", "pi", "qwen", "opencode", "copilot", "crush", "codex", "claude", "gemini", "kimi",
    "freehand", "pax", "deepagents-code", "dcode", "fx", "vibe", "omp", "letta", "autohand",
    "mimo", "codewhale", "codew", "openhands", "vecli", "iflow", "codebuddy", "mcode", "grok",
    "droid", "roo", "frontier-agent", "other", "unavailable",
}


EXACT_MARKERS = {
    "DSH_SHELL", "KILO", "OPENCLAW_SHELL", "HERMES_AGENT", "VTCODE",
    "DEEPAGENTS_CODE", "VIBE_SESSION", "OMPCODE", "AUTOHAND_CLI", "MIMOCODE", "GROK_AGENT",
}

def markdown_value(value):
    """Display complete JSON values without interpreting their Markdown/HTML."""
    text = html.escape(json.dumps(value, ensure_ascii=True, sort_keys=True))
    return "<code>" + text.replace("|", "&#124;").replace("`", "&#96;") + "</code>"


def validate_discovery(value, nonce):
    if (not isinstance(value, dict) or set(value) != {"schema", "nonce", "environment", "ancestry"}
            or value["schema"] not in (1, 2, 3) or value["nonce"] != nonce):
        raise ValueError("Invalid discovery artifact")
    environment = value["environment"]
    if not isinstance(environment, dict) or len(environment) > 256:
        raise ValueError("Invalid discovery environment")
    for name, info in environment.items():
        if (not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,95}", name) or not isinstance(info, dict)
                or set(info) != ({"change", "nonblank", "value"} if value["schema"] >= 2 else {"change", "nonblank"}) or type(info["nonblank"]) is not bool
                or not isinstance(info["change"], str) or info["change"] not in {"added", "removed", "changed", "unchanged"}):
            raise ValueError("Invalid discovery fields")
        if value["schema"] >= 2:
            exported = info["value"]
            if info["change"] == "removed":
                if exported is not None or info["nonblank"]:
                    raise ValueError("Removed variable has a value")
            elif (not isinstance(exported, str)
                  or (value["schema"] == 3 and bool(exported.strip()) != info["nonblank"])):
                raise ValueError("Invalid environment value")
    if (not isinstance(value["ancestry"], list) or not 1 <= len(value["ancestry"]) <= 16
            or any(not isinstance(name, str) or name not in EXECUTABLES for name in value["ancestry"])):
        raise ValueError("Invalid discovery ancestry")
    return value


def read_artifact(path, nonce, validator=validate_discovery):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Artifact missing or invalid")
    return validator(json.loads(path.read_text()), nonce)


def resolve_probe_bin(explicit=None):
    raw = explicit if explicit is not None else os.environ.get("IS_AI_AGENT_PROBE_BIN")
    if not raw:
        return None
    path = Path(raw)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Prebuilt probe binary must be a regular file: {path}")
    size = path.stat().st_size
    if size == 0 or size > 50 * 1024 * 1024:
        raise ValueError(f"Prebuilt probe binary has unexpected size ({size} bytes): {path}")
    return path


def build_probe_binary(output_path, target=None):
    """Build the lab-only agent-probe binary in a disposable directory."""
    output = Path(output_path)
    with tempfile.TemporaryDirectory(prefix="agent-probe-build-") as name:
        build_dir = Path(name)
        for relative in PROBE_BUILD_FILES:
            destination = build_dir / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / relative).read_bytes())
        cargo_toml = build_dir / "Cargo.toml"
        cargo_toml.write_text(
            cargo_toml.read_text() + '\n[[example]]\nname = "probe"\npath = "tests/harnesses/probe.rs"\n'
        )
        cmd = ["cargo", "build", "--locked", "--release", "--example", "probe"]
        if target:
            cmd += ["--target", target]
        subprocess.run(cmd, cwd=build_dir, check=True)
        built = (
            build_dir / "target" / target / "release" / "examples" / "probe"
            if target
            else build_dir / "target" / "release" / "examples" / "probe"
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built, output)
        output.chmod(0o755)
    return output


def build_fingerprint(probe_bin=None):
    digest = hashlib.sha256()
    for relative in BUILD_FILES:
        digest.update(relative.encode() + b"\0" + build_input(relative) + b"\0")
    if probe_bin is not None:
        digest.update(b"prebuilt/agent-probe\0" + Path(probe_bin).read_bytes() + b"\0")
    return digest.hexdigest()


def build_input(relative):
    if relative == "tests/harnesses/harnesses.json":
        return (json.dumps(HARNESS, sort_keys=True, indent=2) + "\n").encode()
    return (ROOT / relative).read_bytes()


def override_version(harness, version):
    HARNESS[harness] = releases.pinned_spec(HARNESS[harness], version)


def docker(*args, check=True, timeout=180):
    result = subprocess.run(["docker", *map(str, args)], capture_output=True, text=True, timeout=timeout)
    if check and result.returncode:
        # Never echo container output by default. Only validated artifacts persist.
        raise RuntimeError("Docker command failed: " + str(args[0]))
    return result


def build(harness, image, probe_bin=None):
    # Explicit allowlist: .git, local secrets, research, and artifacts never enter
    # the build context, even if an unrelated .dockerignore changes later.
    with tempfile.TemporaryDirectory(prefix="agent-test-build-") as name:
        context = Path(name)
        for relative in BUILD_FILES:
            destination = context / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(build_input(relative))
        build_args = []
        if probe_bin is not None:
            staged_probe = context / "prebuilt" / "agent-probe"
            staged_probe.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(probe_bin, staged_probe)
            staged_probe.chmod(0o755)
            build_args += ["--build-arg", "PROBE_SOURCE=prebuilt"]
        spec = HARNESS[harness]
        print(f"Building isolated {harness} {spec['version']} image...", flush=True)
        # Build contains no credentials; normal progress is useful for long pulls.
        subprocess.run(["docker", "build", "-f", str(context / "tests/harnesses/Dockerfile"),
                        "--label", "is-ai-agent.build-sha256=" + build_fingerprint(probe_bin),
                        *build_args,
                        "--build-arg", "HARNESS_PACKAGE=" + spec["package"],
                        "--build-arg", "HARNESS_VERSION=" + spec["version"],
                        "-t", image, str(context)], check=True)


def validate_probe(value, nonce):
    keys = {"schema", "nonce", "library_version", "agent", "signal", "session_present", "markers", "exact_markers", "session_matches", "generic_markers"}
    if not isinstance(value, dict) or set(value) != keys or value["schema"] != 4 or value["nonce"] != nonce:
        raise ValueError("Invalid or stale probe artifact")
    if value["agent"] not in [None, "unknown", *HARNESS] or value["signal"] not in [None, "AGENT", "AI_AGENT", *MARKERS]:
        raise ValueError("Unexpected detector attribution")
    if type(value["session_present"]) is not bool:
        raise ValueError("Invalid session presence")
    for field, names in [("markers", MARKERS), ("exact_markers", EXACT_MARKERS), ("session_matches", SESSIONS)]:
        if not isinstance(value[field], dict) or set(value[field]) != names or any(type(v) is not bool for v in value[field].values()):
            raise ValueError("Invalid probe fields")
    if value["library_version"] != library_version():
        raise ValueError("Probe library version mismatch")
    validate_generic(value["generic_markers"])
    return value


def validate_generic(value):
    if (not isinstance(value, dict) or set(value) != {"AGENT", "AI_AGENT"}
            or any(v not in [None, "unknown", *HARNESS] for v in value.values())):
        raise ValueError("Invalid generic marker classification")
    return value


def library_version():
    return re.search(r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(), re.M)[1]


def _discovery_redacted_match(observed, expected):
    """Allow harnesses that scrub ephemeral broker secrets in stdout (<NAME>=<REDACTED>)."""
    if (not isinstance(observed, dict) or not isinstance(expected, dict)
            or expected.get("schema") != 3 or observed.get("schema") != 3
            or set(observed) != {"schema", "nonce", "environment", "ancestry"}
            or set(expected) != {"schema", "nonce", "environment", "ancestry"}
            or observed["nonce"] != expected["nonce"]
            or observed["ancestry"] != expected["ancestry"]):
        return False
    obs_env, exp_env = observed["environment"], expected["environment"]
    if not isinstance(obs_env, dict) or not isinstance(exp_env, dict) or set(obs_env) != set(exp_env):
        return False
    for name, exp_info in exp_env.items():
        obs_info = obs_env[name]
        if obs_info == exp_info:
            continue
        if not (isinstance(obs_info, dict) and isinstance(exp_info, dict)
                and obs_info.get("change") == exp_info.get("change") == "added"
                and obs_info.get("nonblank") is True and exp_info.get("nonblank") is True
                and obs_info.get("value") == f"{name}=<REDACTED>"):
            return False
    return True


def output_matches(text, probe, depth=0):
    if depth > 8:
        return False
    if isinstance(text, (dict, list)):
        if text == probe or _discovery_redacted_match(text, probe):
            return True
        return any(output_matches(v, probe, depth + 1) for v in (text.values() if isinstance(text, dict) else text))
    if not isinstance(text, str):
        return False
    decoder = json.JSONDecoder()
    for line in text.split("\n"):
        try:
            value = decoder.raw_decode(line[line.index("{"):])[0]
            if output_matches(value, probe, depth + 1):
                return True
        except ValueError:
            pass
    # Some harnesses hard-wrap long single-line stdout (e.g. Grok Build at 2000 chars).
    # Probe and discovery records are compact single-line JSON with escaped newlines,
    # so stripping formatting newlines recovers the intact JSON object.
    if "\n" in text:
        unwrapped = text.replace("\r\n", "").replace("\n", "")
        pos = 0
        while (start := unwrapped.find("{", pos)) != -1:
            try:
                value, end = decoder.raw_decode(unwrapped, start)
                if output_matches(value, probe, depth + 1):
                    return True
                pos = end
            except ValueError:
                pos = start + 1
    return False


def verify_events(raw, command, probe, harness="pi"):
    events = [json.loads(line) for line in raw.split("\n") if line.strip()]
    if harness == "opencode":
        calls = [e["part"] for e in events if e.get("type") == "tool_use"]
        valid = len(calls) == 1 and calls[0].get("tool") == HARNESS["opencode"]["tool"] and calls[0].get("state", {}).get("input", {}).get("command") == command
        success = bool(valid and calls[0]["state"].get("status") == "completed")
        return {"exact_probe_command": bool(valid), "tool_completed": success,
                "tool_output_matches_artifact": success and output_matches(calls[0]["state"].get("output"), probe),
                "agent_settled": any(e.get("type") == "step_finish" and e.get("part", {}).get("reason") == "stop" for e in events)
                                 and not any(e.get("type") == "error" for e in events)}
    if harness == "qwen-code":
        calls = [b for e in events if e.get("type") == "assistant" for b in e.get("message", {}).get("content", [])
                 if isinstance(b, dict) and b.get("type") == "tool_use"]
        results = [b for e in events if e.get("type") == "user" for b in e.get("message", {}).get("content", [])
                   if isinstance(b, dict) and b.get("type") == "tool_result"]
        valid = len(calls) == 1 and calls[0].get("name") == "run_shell_command" and calls[0].get("input", {}).get("command") == command
        success = bool(valid and len(results) == 1 and results[0].get("tool_use_id") == calls[0].get("id") and not results[0].get("is_error", False))
        content = results[0].get("content", "") if success else ""
        if isinstance(content, list):
            content = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
        return {"exact_probe_command": bool(valid), "tool_completed": success,
                "tool_output_matches_artifact": success and output_matches(content, probe),
                "agent_settled": any(e.get("type") == "result" and e.get("subtype") == "success" and e.get("is_error") is False for e in events)}
    starts = [event for event in events if event.get("type") == "tool_execution_start"]
    valid = len(starts) == 1 and starts[0].get("toolName") == "bash" and starts[0].get("args", {}).get("command") == command
    ends = [event for event in events if event.get("type") == "tool_execution_end"]
    success = bool(valid and len(ends) == 1 and ends[0].get("toolCallId") == starts[0].get("toolCallId")
                   and ends[0].get("isError") is False)
    matched = False
    if success:
        for block in ends[0].get("result", {}).get("content", []):
            if block.get("type") != "text":
                continue
            matched |= output_matches(block.get("text", ""), probe)
    return {"exact_probe_command": bool(valid), "tool_completed": success,
            "tool_output_matches_artifact": matched,
            "agent_settled": any(e.get("type") == "agent_settled" for e in events)}


def verify_provider(evidence, command, probe, tool):
    calls, results = evidence.get("calls", []), evidence.get("results", [])
    valid = len(calls) == 1 and calls[0].get("command") == command and calls[0].get("name") == tool
    success = bool(valid and len(results) == 1 and results[0].get("id") == calls[0].get("id")
                   and results[0].get("is_error") is False)
    return {"exact_probe_command": bool(valid), "tool_completed": success,
            "tool_output_matches_artifact": success and output_matches(results[0].get("content"), probe),
            "agent_settled": evidence.get("final_responses", 0) > 0}


def classify_result(report):
    """Collection success means verified execution, independent of detector rules."""
    return "pass" if report["checks"]["real_shell_tool_executed"] else "fail"


def run(args):
    probe_bin = resolve_probe_bin(getattr(args, "probe_bin", None))
    spec = HARNESS[args.harness]
    image = f"is-ai-agent-test-{args.harness}:{spec['version']}"
    if not args.skip_build:
        build(args.harness, image, probe_bin=probe_bin)
    image_fingerprint = docker("image", "inspect", image, "--format",
                               '{{index .Config.Labels "is-ai-agent.build-sha256"}}').stdout.strip()
    if image_fingerprint != build_fingerprint(probe_bin):
        raise ValueError("Image is stale; run again without --skip-build")

    run_id = uuid.uuid4().hex
    prefix = "agent-test-" + run_id[:12]
    network, gateway, agent = prefix, prefix + "-gateway", prefix + "-" + args.harness
    output = ROOT / "target" / "harness-runs" / args.harness / run_id
    output.mkdir(parents=True, mode=0o700)
    harden = ["--cap-drop=ALL", "--security-opt=no-new-privileges", "--read-only",
              "--pids-limit=128", "--memory=2g", "--cpus=2", "--log-driver=none"]
    nonce = uuid.uuid4().hex
    command = f"/usr/local/bin/agent-probe /artifacts/agent.json {nonce}"
    if args.discover:
        command += " --discover"
    report = {"schema": 2, "mode": "mock", "harness": args.harness, "harness_version": spec["version"],
              "timestamp": datetime.now(timezone.utc).isoformat(), "run_id": run_id,
              "scope": "Linux noninteractive CLI shell tool; no PTY, SDK, MCP, resume, or human-command coverage",
              "image_id": docker("image", "inspect", image, "--format", "{{.Id}}").stdout.strip(),
              "build_sha256": image_fingerprint,
              "gateway_image": GATEWAY_IMAGE,
              "gateway_source_sha256": hashlib.sha256((HERE / "gateway.py").read_bytes()).hexdigest(),
              "probe_source_sha256": hashlib.sha256((ROOT / "tests/harnesses/probe.rs").read_bytes()).hexdigest(),
              "adapter_source_sha256": hashlib.sha256(b"".join((HERE / name).read_bytes() for name in
                  ("entrypoint.mjs", "discover.mjs", "gateway.py"))).hexdigest(),
              "platform": docker("image", "inspect", image, "--format", "{{.Os}}/{{.Architecture}}").stdout.strip(),
              "library_source_sha256": hashlib.sha256(b"".join(
                  (ROOT / path).read_bytes() for path in ("src/lib.rs", "src/generated.rs")
                  if (ROOT / path).exists())).hexdigest()}
    try:
        report["stage"] = "gateway"
        docker("network", "create", "--internal", network)
        gw_args = ["create", "--name", gateway, *harden, "--network", network, "--network-alias", "gateway",
                   "--mount", f"type=bind,src={HERE / 'gateway.py'},dst=/gateway.py,readonly",
                   "-e", "PYTHONDONTWRITEBYTECODE=1"]
        gw_args += [GATEWAY_IMAGE, "python", "/gateway.py"]
        docker(*gw_args)
        docker("start", gateway)
        for _ in range(30):
            ready = docker("exec", gateway, "python", "-c",
                           "import socket; socket.create_connection(('127.0.0.1',8080),1).close()", check=False)
            if ready.returncode == 0:
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("Gateway did not start")

        # Only disposable evidence directories are writable host mounts. The
        # agent has no source tree, Docker socket, host HOME, or credential file.
        with tempfile.TemporaryDirectory(prefix="agent-test-evidence-") as temp:
            scratch = Path(temp)
            control_dir, agent_dir = scratch / "control", scratch / "agent"
            for directory in (control_dir, agent_dir):
                directory.mkdir(mode=0o777)
                directory.chmod(0o777)  # container UID 1000 differs from macOS UID
            common = [*harden, "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=512m,mode=1777",
                      "--tmpfs", "/work:rw,nosuid,nodev,size=16m,mode=1777"]
            report["stage"] = "version"
            actual_version = docker("run", "--rm", *common, "--network=none", "-e", "HOME=/tmp", "--entrypoint", spec["executable"], image,
                                    "--version").stdout.strip()
            if not re.search(r"(?<![\d.])" + re.escape(spec.get("reported_version", spec["version"])) + r"(?!\d|\.\d)", actual_version):
                raise ValueError("Installed version differs from test target")
            report["stage"] = "control"
            control = docker("run", "--rm", *common, "--network=none",
                             "--mount", f"type=bind,src={control_dir},dst=/artifacts",
                             "--entrypoint", "/bin/bash", image, "-lc",
                             f"/usr/local/bin/agent-probe /artifacts/control.json {nonce}")
            control_record = validate_probe(json.loads(control.stdout), nonce)
            if json.loads((control_dir / "control.json").read_text()) != control_record:
                raise ValueError("Control file differs from process output")
            report["control"] = control_record
            docker("create", "--name", agent, *common, "--network", "container:" + gateway if spec.get("loopback_gateway") else network,
                   "--mount", f"type=bind,src={agent_dir},dst=/artifacts", image, args.harness,
                   "Run exactly this command once using the shell tool, then stop. Do not set any environment variables, "
                   "edit files, or run any other command: " + command, *([nonce] if args.discover else []))
            report["stage"] = "agent"
            result = docker("start", "--attach", agent, check=False, timeout=150)
            report["container_exit_code"] = int(docker("inspect", agent, "--format", "{{.State.ExitCode}}").stdout)
            report["stage"] = "artifact"
            artifact = agent_dir / "agent.json"
            if artifact.is_symlink() or not artifact.is_file() or artifact.stat().st_size > 4096:
                raise ValueError("Probe artifact missing or invalid")
            report["probe"] = validate_probe(json.loads(artifact.read_text()), nonce)
            report["stage"] = "events"
            if spec.get("evidence") == "provider":
                evidence = docker("exec", gateway, "python", "-c",
                    "import urllib.request; print(urllib.request.urlopen('http://localhost:8080/evidence').read().decode())").stdout
                report["execution"] = verify_provider(json.loads(evidence), command, report["probe"], spec["tool"])
            else:
                report["execution"] = verify_events(result.stdout, command, report["probe"], args.harness)
            if args.discover:
                report["configured_control"] = read_artifact(agent_dir / "configured.json", nonce, validate_probe)
                report["discovery"] = {
                    "configured": read_artifact(agent_dir / "configured.json.discovery.json", nonce),
                    "agent": read_artifact(agent_dir / "agent.json.discovery.json", nonce),
                }
                if spec.get("evidence") == "provider":
                    observed = verify_provider(json.loads(evidence), command, report["discovery"]["agent"], spec["tool"])
                else:
                    observed = verify_events(result.stdout, command, report["discovery"]["agent"], args.harness)
                report["execution"]["discovery_matches_tool_output"] = all(observed.values())
                if args.harness == "cline":
                    report["non_agent_control"] = read_artifact(agent_dir / "nonagent.json", nonce, validate_probe)
                    report["discovery"]["non_agent"] = read_artifact(agent_dir / "nonagent.json.discovery.json", nonce)
                    report["discovery"]["non_agent_surface"] = "cline skill list; npx dependency replaced by argument-checking probe; no agent turn"

        p = report["probe"]
        report["checks"] = {
            "plain_shell_not_detected": control_record["agent"] is None,
            "real_shell_tool_executed": all(report["execution"].values()) and report["container_exit_code"] == 0,
            "harness_identified": p["agent"] == args.harness,
        }
        if args.discover:
            report["checks"]["configured_environment_not_detected"] = report["configured_control"]["agent"] is None
            if "non_agent_control" in report:
                report["checks"]["non_agent_command_not_detected"] = report["non_agent_control"]["agent"] is None
        report["status"] = classify_result(report)
        report["stage"] = "complete"
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as error:
        # Exception details could contain arbitrary harness text. Persist type only.
        report["status"] = "error"
        report["error_type"] = type(error).__name__
    finally:
        for name in (agent, gateway):
            docker("rm", "--force", name, check=False)
        docker("network", "rm", network, check=False)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    for key in ("control", "probe", "configured_control", "non_agent_control", "discovery"):
        if key in report:
            (output / (key + ".json")).write_text(json.dumps(report[key], indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("Report: " + str(output / "report.json"))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness", choices=list(HARNESS), default="pi")
    parser.add_argument("--skip-build", action="store_true", help="Use an already-built image for unchanged source")
    parser.add_argument("--discover", action="store_true", help="Compare configured and tool environments with exact values (mock only)")
    parser.add_argument("--version", help="Select a reviewed version or trial an exact npm release without changing the manifest")
    parser.add_argument("--probe-bin", help="Use a prebuilt Linux agent-probe binary instead of compiling Rust inside Docker")
    parser.add_argument("--build-probe", help="Build the lab-only agent-probe binary to this path and exit")
    parser.add_argument("--probe-target", help="Optional Cargo target triple for --build-probe (e.g. x86_64-unknown-linux-musl)")
    args = parser.parse_args()
    if args.build_probe:
        output = build_probe_binary(args.build_probe, target=args.probe_target)
        print(f"Built agent-probe: {output}")
        raise SystemExit(0)
    if args.version:
        override_version(args.harness, args.version)
    raise SystemExit(run(args))
