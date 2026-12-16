#!/usr/bin/env python3
"""Content-free watchdog for Claude Code subagent transcripts.

Usage:
  agent-watch.py [transcript.jsonl | --agent ID] [--watch] [--json]
                 [--stall-seconds N] [--budget-minutes N] [--asof-minute N]

With no transcript it picks the newest subagent transcript that has not finished
(falling back to the newest). It never prints prompts, file contents or tool inputs:
only timestamps, ids, tool names, model, effort and token counts.

Signals (see docs/agent-budget-guide.md):
  stall   an API request with no response for --stall-seconds (default 180)
  over    elapsed time past the agent's time budget (100%)
  warn    80% of budget
  info    50% of budget
Exit code: 0 clean, 1 warn/info only, 2 stall or over budget.
--asof-minute N evaluates the transcript as it stood N minutes after its first
event (replay of a past run).
"""
import argparse
import collections
import glob
import json
import os
import sys
import time
from datetime import datetime, timezone

READ_ONLY = {"Read", "Grep", "Glob"}
BUDGET_MIN = {"researcher": 12, "story-writer": 12, "spec-writer": 15, "validator": 15,
              "test-verifier": 40, "backend-builder": 15, "frontend-builder": 15}
DEFAULT_BUDGET = 15
HIGH_EFFORT = {"high", "xhigh", "max"}


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def newest_transcript():
    files = glob.glob(os.path.expanduser("~/.claude/projects/*/*/subagents/agent-*.jsonl"))
    files.sort(key=os.path.getmtime, reverse=True)
    for f in files:
        if not load_meta(f).get("finished") and not load_meta(f).get("stoppedByUser"):
            return f
    return files[0] if files else None


def find_agent(agent_id):
    hits = glob.glob(os.path.expanduser(f"~/.claude/projects/*/*/subagents/agent-{agent_id}.jsonl"))
    return hits[0] if hits else None


def load_meta(path):
    mp = path[:-len(".jsonl")] + ".meta.json"
    try:
        with open(mp) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def read_rows(path):
    rows = []
    with open(path, errors="ignore") as f:
        for line in f:
            try:
                r = json.loads(line)
                r["_t"] = parse_ts(r["timestamp"])
            except (ValueError, KeyError, TypeError):
                continue
            rows.append(r)
    rows.sort(key=lambda r: r["_t"])
    return rows


def analyze(path, asof_minute=None, stall_seconds=180, budget_minutes=None, now=None):
    meta = load_meta(path)
    rows = read_rows(path)
    if not rows:
        return {"path": path, "error": "no timestamped events"}
    start = rows[0]["_t"]
    finished = bool(meta.get("finished") or meta.get("stoppedByUser"))
    if asof_minute is not None:
        asof = start.timestamp() + asof_minute * 60
        rows = [r for r in rows if r["_t"].timestamp() <= asof]
        finished = False
    elif finished:
        asof = rows[-1]["_t"].timestamp()
    else:
        asof = (now or datetime.now(timezone.utc)).timestamp()
    tool_ids, tools, messages = set(), collections.Counter(), {}
    requests, responses = [], []
    for r in rows:
        if r.get("type") == "api-request":
            requests.append(r["_t"].timestamp())
        elif r.get("type") == "assistant":
            responses.append(r["_t"].timestamp())
            m = r.get("message") or {}
            if m.get("id"):
                messages[m["id"]] = (m.get("model"), (m.get("usage") or {}).get("output_tokens", 0), r.get("effort"))
            for c in m.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("id") not in tool_ids:
                    tool_ids.add(c.get("id"))
                    tools[c.get("name", "?")] += 1
    unanswered = []
    for i, q in enumerate(requests):
        nxt = requests[i + 1] if i + 1 < len(requests) else None
        if any(q <= a and (nxt is None or a < nxt) for a in responses):
            continue
        unanswered.append((q, (nxt if nxt is not None else asof) - q, nxt is None))
    stalls = [u for u in unanswered if u[1] >= stall_seconds and not (u[2] and finished)]
    models = collections.Counter(v[0] for v in messages.values())
    efforts = collections.Counter(v[2] for v in messages.values() if v[2])
    model = models.most_common(1)[0][0] if models else meta.get("model")
    effort = efforts.most_common(1)[0][0] if efforts else None
    agent = meta.get("agentType") or "unknown"
    budget = budget_minutes or BUDGET_MIN.get(agent, DEFAULT_BUDGET)
    high = "opus" in str(model) or str(meta.get("model")) == "opus" or effort in HIGH_EFFORT
    if budget_minutes is None and high:
        budget = min(budget, 15)
    elapsed = (asof - start.timestamp()) / 60
    findings = []
    for n, (q, age, openreq) in enumerate(stalls):
        at = (q - start.timestamp()) / 60
        if n == 0:
            findings.append({"level": "stall", "msg": f"API request at minute {at:.1f} had no response for {age/60:.1f} min"
                             + (" (still waiting)" if openreq else "")})
    if len(stalls) > 1:
        findings.append({"level": "stall", "msg": f"{len(stalls)} stalled requests in total, {sum(u[1] for u in stalls)/60:.1f} min lost"})
    if elapsed >= budget:
        findings.append({"level": "over", "msg": f"{elapsed:.1f} min elapsed, time budget {budget} min"})
    elif elapsed >= 0.8 * budget:
        findings.append({"level": "warn", "msg": f"80% of the {budget} min budget used ({elapsed:.1f} min)"})
    elif elapsed >= 0.5 * budget and not finished:
        findings.append({"level": "info", "msg": f"50% of the {budget} min budget used ({elapsed:.1f} min)"})
    if high and not finished:
        findings.append({"level": "info", "msg": f"high-cost launch (model {model}, effort {effort}); budget capped at {budget} min"})
    last_resp = max(responses) if responses else None
    return {"path": path, "agent": agent, "model": model, "effort": effort, "finished": finished,
            "stopped_by_user": bool(meta.get("stoppedByUser")), "elapsed_min": round(elapsed, 1),
            "budget_min": budget, "tool_calls": sum(tools.values()), "read_only_calls": sum(tools[t] for t in READ_ONLY),
            "tools": dict(tools.most_common()), "api_requests": len(requests), "responses": len(messages),
            "unanswered_requests": len(unanswered), "unanswered_min": round(sum(u[1] for u in unanswered) / 60, 1),
            "output_tokens": sum(v[1] for v in messages.values()),
            "last_response_age_s": None if last_resp is None else round(asof - last_resp),
            "findings": findings}


def exit_code(result):
    levels = {f["level"] for f in result.get("findings", [])}
    return 2 if levels & {"stall", "over"} else 1 if levels else 0


def render(r):
    if "error" in r:
        return f"{r['path']}: {r['error']}"
    out = [f"agent: {r['agent']} | model: {r['model']} | effort: {r['effort']} | "
           f"{'finished' if r['finished'] else 'running'}{' (stopped by user)' if r['finished'] and r['stopped_by_user'] else ''}",
           f"elapsed: {r['elapsed_min']} min of {r['budget_min']} min budget | last response {r['last_response_age_s']}s before as-of",
           f"tool calls (unique): {r['tool_calls']} {r['tools']} | responses: {r['responses']} | api requests: {r['api_requests']} "
           f"| unanswered: {r['unanswered_requests']} ({r['unanswered_min']} min) | output tokens: {r['output_tokens']}"]
    out += [f"[{f['level'].upper()}] {f['msg']}" for f in r["findings"]] or ["ok: no stall or budget signal"]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcript", nargs="?")
    ap.add_argument("--agent")
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--stall-seconds", type=int, default=180)
    ap.add_argument("--budget-minutes", type=float)
    ap.add_argument("--asof-minute", type=float)
    a = ap.parse_args(argv)
    path = a.transcript or (find_agent(a.agent) if a.agent else newest_transcript())
    if not path:
        sys.exit("no subagent transcript found")
    while True:
        r = analyze(path, a.asof_minute, a.stall_seconds, a.budget_minutes)
        print(json.dumps(r) if a.json else render(r))
        code = exit_code(r) if "error" not in r else 1
        if not a.watch or r.get("finished"):
            return code
        time.sleep(60)


if __name__ == "__main__":
    sys.exit(main())
