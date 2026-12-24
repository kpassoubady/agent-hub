#!/usr/bin/env python3
"""Record the one-touch approval of a batch segment and decide when a story must re-stop.

record: after the owner answers the segment's approval list, once per story.
check:  before and during that story's build. Exit 0 = still covered by the approval,
        3 = material change (re-stop this story only), 2 = no usable record (stop).
cite:   print the approval record lines for the PR body.

Material change: a new risk trigger, a higher tier, a file outside the approved
scope, changed story text, or a decision the owner has not answered. Fewer
triggers, files or decisions are not material.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def triggers_of(risk_line):
    """Triggers declared `yes` (or listed by name). None if the line is unreadable."""
    body = re.sub(r"^\s*\**\s*risk triggers\s*\**\s*:\**", "", risk_line or "",
                  flags=re.I).strip().rstrip(".")
    if not body:
        return None
    if body.lower() == "none":
        return []
    found = []
    for part in re.split(r"[,;]", body):
        m = re.match(r"^\s*`?([a-z][a-z-]+)`?\s*(?:[:=]\s*`?(yes|no)\b.*)?$",
                     part.strip(), flags=re.I)
        if not m:
            return None
        if (m.group(2) or "yes").lower() == "yes":
            found.append(m.group(1).lower())
    return sorted(set(found))


def text_hash(path):
    """Hash of a story or brief, ignoring only the STATUS markers the factory appends."""
    lines = [line.rstrip() for line in Path(path).read_text(encoding="utf-8").splitlines()
             if not re.match(r"^\**STATUS:\**\s*(APPROVED|AUTO-APPROVED|DRAFT)\b[^A-Za-z]*(\(autonomy=\w+\))?\**$",
                              line)]
    return hashlib.sha256("\n".join(lines).strip().encode()).hexdigest()


def load(state):
    path = Path(state)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save(state, records):
    path = Path(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def facts(args):
    return {
        "triggers": triggers_of(args.risk_line),
        "tier": args.tier,
        "files": sorted({f.strip() for f in args.file if f.strip()}),
        "decisions": sorted({d.strip() for d in args.decision if d.strip()}),
        "story_hash": text_hash(args.story_file),
        "brief_hash": text_hash(args.brief_file),
    }


def changes(approved, now):
    reasons = []
    if now["triggers"] is None:
        reasons.append("risk-trigger line missing or unreadable")
    else:
        new = sorted(set(now["triggers"]) - set(approved["triggers"]))
        if new:
            reasons.append("new risk trigger: " + ", ".join(new))
    if now["tier"] > approved["tier"]:
        reasons.append(f"tier rose {approved['tier']} -> {now['tier']}")
    new = sorted(set(now["files"]) - set(approved["files"]))
    if new:
        reasons.append("scope change: " + ", ".join(new))
    if now["story_hash"] != approved["story_hash"]:
        reasons.append("scope change: story text differs from the approved one")
    if now["brief_hash"] != approved["brief_hash"]:
        reasons.append("scope change: brief text differs from the approved one")
    new = sorted(set(now["decisions"]) - set(approved["decisions"]))
    if new:
        reasons.append("new decision: " + "; ".join(new))
    return reasons


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["record", "check", "cite"])
    parser.add_argument("--state", required=True, help="path to approvals.json")
    parser.add_argument("--story", action="append", default=[], help="repeatable for cite")
    parser.add_argument("--risk-line")
    parser.add_argument("--tier", type=int, choices=[0, 1, 2, 3])
    parser.add_argument("--file", action="append", default=[], help="repeatable")
    parser.add_argument("--decision", action="append", default=[], help="repeatable")
    parser.add_argument("--story-file")
    parser.add_argument("--brief-file")
    parser.add_argument("--approved-at", help="date of the owner's reply")
    args = parser.parse_args(argv)

    try:
        records = load(args.state)
    except (OSError, ValueError) as error:
        print(f"unreadable approval state: {error}", file=sys.stderr)
        return 2

    if args.command == "cite":
        if not records:
            print("no approval record", file=sys.stderr)
            return 2
        print("## Approval record")
        try:
            for story in args.story or records:
                r = records[story]
                line = (f"- {story}: approved {r['approved_at']} in the segment approval; "
                        f"Tier {r['tier']}; triggers: {', '.join(r['triggers']) or 'none'}")
                if r.get("restopped"):
                    line += f"; NOT covered, re-stopped: {r['restopped']}"
                print(line)
        except (KeyError, TypeError) as error:
            print(f"no usable approval record: {error}", file=sys.stderr)
            return 2
        return 0

    if (len(args.story) != 1 or args.tier is None or args.risk_line is None
            or not args.file or not args.story_file or not args.brief_file):
        parser.error(f"{args.command} needs one --story, --tier, --risk-line, "
                     "--file, --story-file and --brief-file")
    story = args.story[0]

    try:
        now = facts(args)
    except OSError as error:
        print(f"unreadable story or brief file: {error}", file=sys.stderr)
        return 2

    if args.command == "record":
        if now["triggers"] is None or not args.approved_at:
            print("record needs a readable risk-trigger line and --approved-at",
                  file=sys.stderr)
            return 2
        records[story] = {**now, "approved_at": args.approved_at}
        save(args.state, records)
        return 0

    try:
        reasons = changes(records[story], now)
        approved_at = records[story]["approved_at"]
    except (KeyError, TypeError) as error:
        print(f"{story}: no usable approval record: {error}", file=sys.stderr)
        return 2
    if reasons:
        records[story]["restopped"] = " | ".join(reasons)
        save(args.state, records)
        print(f"{story}: RE-STOP: {records[story]['restopped']}")
        return 3
    if records[story].pop("restopped", None) is not None:
        save(args.state, records)
    print(f"{story}: covered by the approval of {approved_at}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
