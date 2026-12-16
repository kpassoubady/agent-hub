#!/usr/bin/env python3
"""PreToolUse hook (matcher: Write|Edit|MultiEdit|NotebookEdit|Bash) that confines restricted subagents.

Restricted agent types and what they may write (hook input carries `agent_type`; calls made by the
main session carry none and are never restricted):

  spec-writer   Write only to <project>/.claude/feature-factory/<slug>/03-spec.md.
                Edit, MultiEdit, NotebookEdit and Bash are denied outright.
                The draft path is explicitly allowed (Claude Code otherwise treats writes under `.claude/`
                as sensitive and refuses them in non-interactive background agents, even in bypass mode).

The path is resolved with realpath (so `..` and symlinks cannot escape) and must have exactly the
shape .../.claude/feature-factory/<slug>/03-spec.md, inside the project the session runs in (the hook input's
`cwd` and the path's project root must be the same directory or one inside the other). Fails open on malformed input, logging one content-free line to ~/.claude/agent-hooks-errors.log
(reported by agent-hooks-check.py).
See docs/agent-budget-guide.md.
"""
import json
import os
import sys
import time

RESTRICTED = {"spec-writer": "03-spec.md"}


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def allow(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                             "permissionDecisionReason": reason}}))


def related(a, b):
    try:
        return os.path.commonpath([a, b]) in (a, b)
    except ValueError:
        return False


def state_draft_ok(path, name, cwd=None):
    real = os.path.realpath(path)
    parts = real.split(os.sep)
    if not (len(parts) >= 4 and parts[-1] == name and parts[-3] == "feature-factory" and parts[-4] == ".claude"):
        return False
    return not cwd or related(os.path.realpath(cwd), os.sep.join(parts[:-4]) or os.sep)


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
        agent, tool = d.get("agent_type"), d.get("tool_name")
        if agent not in RESTRICTED:
            return
        if tool == "Write":
            path = (d.get("tool_input") or {}).get("file_path") or ""
            if path and state_draft_ok(path, RESTRICTED[agent], d.get("cwd")):
                allow(f"{agent} draft file")
                return
            deny(f"{agent} may only Write <project>/.claude/feature-factory/<slug>/{RESTRICTED[agent]}; refused: {os.path.basename(path) or 'no path'}")
        elif tool in ("Edit", "MultiEdit", "NotebookEdit", "Bash"):
            deny(f"{agent} has no {tool}: it may only Write its draft file {RESTRICTED[agent]}")
    except Exception as exc:
        log_error("agent-budget.py", exc)


if __name__ == "__main__":
    main()
