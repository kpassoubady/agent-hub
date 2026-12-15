#!/usr/bin/env python3
"""PreToolUse hook (matcher: Agent) that keeps subagent launches on their agent-file defaults.

A per-call `model` or `effort` on the Agent tool overrides the agent file's frontmatter
(verified on Claude Code 2.1.332 and 2.1.346). This hook strips them unless the call's
`description` carries an override tag with a reason from the closed list:

    [override: architecture]   [override: security]   [override: recovery-after-failure]

Scope: only the hub's own agent types (the factory chain and planner) are gated, so a user-level
install does not change calls to other subagents such as Explore or general-purpose. Set
AGENT_GATE_TYPES to a comma-separated list to change that, or to `*` for every agent type.

Content-free log line per decision in <cwd>/.claude/agent-gate.log. Fails open: any
error means the call proceeds unchanged and one content-free line is appended to
~/.claude/agent-hooks-errors.log, which agent-hooks-check.py reports. See docs/agent-budget-guide.md.
"""
import json
import os
import re
import sys
import time

HUB_AGENTS = {"researcher", "story-writer", "spec-writer", "backend-builder", "frontend-builder",
              "test-verifier", "validator", "planner"}
TAG = re.compile(r"\[override:\s*(architecture|security|recovery-after-failure)\s*\]", re.I)


def log_error(script, exc):
    try:
        path = os.path.expanduser("~/.claude/agent-hooks-errors.log")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "script": script,
                                "error": type(exc).__name__}) + "\n")
    except OSError:
        pass


def main():
    try:
        d = json.load(sys.stdin)
        ti = d.get("tool_input") or {}
        if d.get("tool_name") != "Agent" or not ("model" in ti or "effort" in ti):
            return
        scope = os.environ.get("AGENT_GATE_TYPES", "").strip()
        if scope != "*" and ti.get("subagent_type") not in (set(scope.split(",")) if scope else HUB_AGENTS):
            return
        reason = TAG.search(str(ti.get("description", "")))
        action = "allowed-override" if reason else "stripped"
        try:
            with open(f"{d.get('cwd') or '.'}/.claude/agent-gate.log", "a") as log:
                log.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                      "subagent_type": ti.get("subagent_type"), "model": ti.get("model"),
                                      "effort": ti.get("effort"), "action": action,
                                      "reason": reason.group(1).lower() if reason else None}) + "\n")
        except OSError:
            pass
        if reason:
            return
        new = {k: v for k, v in ti.items() if k not in ("model", "effort")}
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": new,
            "permissionDecisionReason": "agent-launch-gate: per-call model/effort removed; add "
            "[override: architecture|security|recovery-after-failure] to the description to override"}}))
    except Exception as exc:
        log_error("agent-launch-gate.py", exc)


if __name__ == "__main__":
    main()
