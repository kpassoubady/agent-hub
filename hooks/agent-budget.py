#!/usr/bin/env python3
"""PreToolUse hook (matcher: Write|Edit|MultiEdit|NotebookEdit|Bash) that confines restricted subagents.

Restricted agent types and what they may write (hook input carries `agent_type`; calls made by the
main session carry none and are never restricted):

  spec-writer   Write only to <project>/.claude/feature-factory/<slug>/03-spec.md.
                Edit, MultiEdit, NotebookEdit and Bash are denied outright.
                The draft path is explicitly allowed (Claude Code otherwise treats writes under `.claude/`
                as sensitive and refuses them in non-interactive background agents, even in bypass mode).

The path is resolved with realpath (so `..` and symlinks cannot escape) and must have exactly the
shape .../.claude/feature-factory/<slug>/03-spec.md. Fails open on malformed input.
See docs/agent-budget-guide.md.
"""
import json
import os
import sys

RESTRICTED = {"spec-writer": "03-spec.md"}


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def allow(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                             "permissionDecisionReason": reason}}))


def state_draft_ok(path, name):
    real = os.path.realpath(path)
    parts = real.split(os.sep)
    return len(parts) >= 4 and parts[-1] == name and parts[-3] == "feature-factory" and parts[-4] == ".claude"


def main():
    try:
        d = json.load(sys.stdin)
        agent, tool = d.get("agent_type"), d.get("tool_name")
        if agent not in RESTRICTED:
            return
        if tool == "Write":
            path = (d.get("tool_input") or {}).get("file_path") or ""
            if path and state_draft_ok(path, RESTRICTED[agent]):
                allow(f"{agent} draft file")
                return
            deny(f"{agent} may only Write <project>/.claude/feature-factory/<slug>/{RESTRICTED[agent]}; refused: {os.path.basename(path) or 'no path'}")
        elif tool in ("Edit", "MultiEdit", "NotebookEdit", "Bash"):
            deny(f"{agent} has no {tool}: it may only Write its draft file {RESTRICTED[agent]}")
    except Exception:
        return


if __name__ == "__main__":
    main()
