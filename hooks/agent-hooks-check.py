#!/usr/bin/env python3
"""Preflight check that the agent guardrail hooks are present, current, wired and working.

The hooks fail open on purpose (a broken hook must not block every tool call), so enforcement can
vanish silently: a deleted or corrupted script, python3 missing, a hub update never copied over,
or the settings entry removed. This check turns that silence into a loud report.

Usage:
  agent-hooks-check.py [--dir DIR] [--hub HUB_DIR] [--project DIR] [--json]
  agent-hooks-check.py --write-manifest        # maintainer: refresh agent-hooks.sha256 next to this script

Checks (exit 0 only if all pass, else 1):
  files      each hook script exists in DIR (default ~/.claude/hooks)
  checksum   each matches DIR/agent-hooks.sha256, and the hub's script when --hub is given (STALE if not)
  wiring     user, project and project-local settings.json contain a PreToolUse entry whose matcher covers
             the tool and whose command names the script (plugin-provided hooks are not inspected)
  smoke      python3 is on PATH and the installed scripts behave on a synthetic payload
  errors     one-line count of fail-open errors logged in the last 24 hours
"""
import argparse
import calendar
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

SCRIPTS = ["agent-launch-gate.py", "agent-budget.py", "agent-watch.py"]
WIRING = {"agent-launch-gate.py": "Agent", "agent-budget.py": "Write"}
MANIFEST = "agent-hooks.sha256"
HERE = os.path.dirname(os.path.abspath(__file__))


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_manifest(path):
    out = {}
    try:
        with open(path) as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2:
                    out[parts[1]] = parts[0]
    except OSError:
        pass
    return out


def write_manifest():
    with open(os.path.join(HERE, MANIFEST), "w") as f:
        for s in SCRIPTS:
            f.write(f"{sha(os.path.join(HERE, s))}  {s}\n")
    print(f"wrote {os.path.join(HERE, MANIFEST)}")


def matcher_covers(matcher, tool):
    if matcher in ("", "*"):
        return True
    try:
        return re.fullmatch(matcher, tool) is not None
    except re.error:
        return False


def wired(script, tool, settings_files):
    for path in settings_files:
        try:
            with open(path) as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        for entry in (d.get("hooks") or {}).get("PreToolUse", []):
            if matcher_covers(entry.get("matcher", ""), tool) and any(
                    script in (h.get("command") or "") for h in entry.get("hooks", [])):
                return path
    return None


def run_hook(path, payload):
    p = subprocess.run(["python3", path], input=json.dumps(payload), capture_output=True, text=True, timeout=10)
    return json.loads(p.stdout) if p.stdout.strip() else None


def check(directory, hub, project):
    items = []
    manifest = read_manifest(os.path.join(directory, MANIFEST))
    hub_manifest = read_manifest(os.path.join(hub, MANIFEST)) if hub else {}
    if not manifest:
        items.append(("checksum", False, f"{MANIFEST} missing in {directory}: cannot verify the installed scripts"))
    for s in SCRIPTS:
        p = os.path.join(directory, s)
        if not os.path.isfile(p):
            items.append(("files", False, f"{s} MISSING from {directory}"))
            continue
        digest = sha(p)
        problems = []
        if manifest and manifest.get(s) != digest:
            problems.append("differs from the installed manifest (corrupted or edited)")
        hub_script = os.path.join(hub, s) if hub else None
        if hub_script and os.path.isfile(hub_script) and sha(hub_script) != digest:
            problems.append("STALE: differs from the hub copy, re-copy hooks/")
        items.append(("files", not problems, f"{s} " + ("; ".join(problems) if problems else "present, checksum ok")))
    claude_home = os.path.expanduser("~/.claude")
    settings = [os.path.join(claude_home, "settings.json")]
    if project:
        settings += [os.path.join(project, ".claude", "settings.json"), os.path.join(project, ".claude", "settings.local.json")]
    for s, tool in WIRING.items():
        where = wired(s, tool, settings)
        items.append(("wiring", bool(where), f"{s} wired for {tool} in {where}" if where else f"{s} NOT WIRED for tool {tool} in any settings file checked"))
    if not shutil.which("python3"):
        items.append(("smoke", False, "python3 not on PATH: every hook command exits 2 and is swallowed by `|| exit 0`"))
    else:
        try:
            gate = os.path.join(directory, "agent-launch-gate.py")
            out = run_hook(gate, {"tool_name": "Agent", "cwd": "/nonexistent",
                                  "tool_input": {"subagent_type": "spec-writer", "model": "opus", "effort": "xhigh", "description": "smoke"}})
            ok = bool(out) and "model" not in out["hookSpecificOutput"]["updatedInput"]
            items.append(("smoke", ok, "launch gate strips a per-call model" if ok else "launch gate did NOT strip a per-call model"))
            bud = os.path.join(directory, "agent-budget.py")
            out = run_hook(bud, {"tool_name": "Write", "agent_type": "spec-writer", "tool_input": {"file_path": "/tmp/x/src/a.ts"}})
            ok = bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"
            items.append(("smoke", ok, "budget hook denies a spec-writer write outside the draft path" if ok else "budget hook did NOT deny an out-of-scope write"))
        except Exception as exc:
            items.append(("smoke", False, f"smoke test could not run: {type(exc).__name__}"))
    errs = 0
    try:
        with open(os.path.join(claude_home, "agent-hooks-errors.log")) as f:
            for line in f:
                try:
                    t = calendar.timegm(time.strptime(json.loads(line)["ts"], "%Y-%m-%dT%H:%M:%SZ"))
                except (ValueError, KeyError):
                    continue
                errs += time.time() - t < 86400
    except OSError:
        pass
    items.append(("errors", errs == 0, f"{errs} fail-open hook error(s) in the last 24 h" + (f" (see {claude_home}/agent-hooks-errors.log)" if errs else "")))
    return items


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=os.path.expanduser("~/.claude/hooks"))
    ap.add_argument("--hub")
    ap.add_argument("--project", default=os.getcwd())
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-manifest", action="store_true")
    a = ap.parse_args(argv)
    if a.write_manifest:
        return write_manifest()
    items = check(a.dir, a.hub, a.project)
    bad = [i for i in items if not i[1]]
    if a.json:
        print(json.dumps({"ok": not bad, "items": [{"check": c, "ok": ok, "detail": d} for c, ok, d in items]}))
    else:
        print("agent-hooks check: " + ("OK" if not bad else "PROBLEM - agent guardrail ENFORCEMENT IS NOT FULLY ACTIVE"))
        for c, ok, d in items:
            print(f"  [{'ok' if ok else 'FAIL'}] {c}: {d}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
