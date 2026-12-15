#!/usr/bin/env python3
"""Make a content-free copy of a Claude Code subagent transcript for use as a test fixture.

Usage: sanitize_transcript.py <agent-X.jsonl> <out.jsonl>
Keeps only timing and structure (plus first/last event markers): api-request ids/timestamps and assistant message ids,
model, effort, output_tokens and tool_use ids/names. Drops every prompt, text, tool input
and tool result. Also writes <out>.meta.json (agentType, model, finished/stoppedByUser only).
"""
import json
import sys


def main(src, dst):
    kept = 0
    stamps = []
    with open(dst, "w") as out:
        for line in open(src, errors="ignore"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("timestamp"):
                stamps.append(r["timestamp"])
            t = r.get("type")
            if t == "api-request":
                row = {"type": t, "timestamp": r["timestamp"], "id": r.get("id")}
            elif t == "assistant":
                m = r.get("message") or {}
                content = []
                for c in m.get("content") or []:
                    if c.get("type") == "tool_use":
                        content.append({"type": "tool_use", "id": c.get("id"), "name": c.get("name")})
                    else:
                        content.append({"type": c.get("type")})
                row = {"type": t, "timestamp": r["timestamp"], "effort": r.get("effort"),
                       "message": {"id": m.get("id"), "model": m.get("model"),
                                   "usage": {"output_tokens": (m.get("usage") or {}).get("output_tokens", 0)},
                                   "content": content}}
            else:
                continue
            out.write(json.dumps(row) + "\n")
            kept += 1
        for ts in (min(stamps), max(stamps)) if stamps else ():
            out.write(json.dumps({"type": "marker", "timestamp": ts}) + "\n")
    meta_src = src[:-len(".jsonl")] + ".meta.json"
    try:
        meta = json.load(open(meta_src))
    except (OSError, ValueError):
        meta = {}
    safe = {k: meta[k] for k in ("agentType", "model", "finished", "stoppedByUser") if k in meta}
    json.dump(safe, open(dst[:-len(".jsonl")] + ".meta.json", "w"))
    print(f"kept {kept} rows -> {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
