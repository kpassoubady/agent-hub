#!/usr/bin/env python3
"""Derive the risk tier (0-3) of a feature-factory run from mechanical facts.

The orchestrator extracts the facts with grep/count on the run's own artifacts
and passes them in; this script only applies the table in
docs/autonomy-guide.md section 3a. It never reads the repository and never
asks an agent anything. A missing `Risk triggers` line fails closed to Tier 3. Unusable arguments
or an unreadable --json file print an error and exit 2 without a tier; the
caller must treat that as Tier 3.

Usage:
  derive-tier.py --risk-line "Risk triggers: migration=no, ..." \
      [--backend yes|no] [--frontend yes|no] [--data-model yes|no] \
      [--api yes|no] [--prose-only yes|no] [--story-ready yes|no]
  derive-tier.py --json facts.json

Output: one JSON object {"tier", "base", "fell_through", "reasons"}.
Exit 0 always for a derived tier; exit 2 on unusable arguments.
"""
import argparse
import json
import re
import sys

TRIGGERS = [
    "migration", "new-dependency", "auth-security", "breaking-contract",
    "tenant-isolation", "secrets", "environment-missing",
    "money-movement", "data-deletion",
]
# Triggers that force Tier 3 handling (human approval at every autonomy level).
TIER3 = ["migration", "auth-security", "tenant-isolation", "money-movement",
         "data-deletion", "secrets"]
# Triggers that keep a change out of Tier 1 but do not force Tier 3.
WIDENING = ["new-dependency", "breaking-contract", "environment-missing"]


def parse_risk_line(line):
    """Parse 'Risk triggers: a=yes, b=no'. A trigger that is absent or has a
    value other than yes/no is treated as yes (fail closed)."""
    found = {}
    m = re.search(r"Risk triggers:\s*(.*)$", line or "")
    if m:
        for part in m.group(1).split(","):
            if "=" in part:
                k, v = (s.strip().lower() for s in part.split("=", 1))
                found[k] = v
    return {t: found.get(t) != "no" for t in TRIGGERS}, bool(m)


def derive(triggers, backend, frontend, data_model, api, prose_only,
           story_ready, line_present=True):
    reasons = []
    if not line_present:
        return {"tier": 3, "base": 3, "fell_through": False,
                "reasons": ["Risk triggers line absent: fail closed"]}

    # Shape tier, before triggers.
    one_side = backend != frontend
    widening = [t for t in WIDENING if triggers[t]]
    if (prose_only and not backend and not frontend and not data_model
            and not api and not any(triggers.values())):
        base = 0
        reasons.append("prose-only change, no builders, no data/API change, no trigger")
    elif (one_side and not data_model and not api and not widening):
        if story_ready:
            base = 1
            reasons.append("single builder side, no data/API change, story ready")
        else:
            base = 2
            reasons.append("single builder side but story not ready: Tier 2")
    else:
        base = 2
        reasons.append("code or config change wider than Tier 1, or not provably prose")

    # Trigger override: any Tier 3 trigger, or a schema change, raises to 3.
    fired = [t for t in TIER3 if triggers[t]]
    if data_model and "schema" not in fired:
        fired.append("schema")
    if fired:
        reasons.append("Tier 3 trigger: " + ", ".join(fired))
        return {"tier": 3, "base": base, "fell_through": base == 2,
                "reasons": reasons}
    return {"tier": base, "base": base, "fell_through": False,
            "reasons": reasons}


def yn(v):
    return str(v).strip().lower() == "yes"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--json")
    p.add_argument("--risk-line")
    for f in ("backend", "frontend", "data-model", "api", "prose-only",
              "story-ready"):
        p.add_argument("--" + f, default="no")
    a = p.parse_args(argv)
    try:
        if a.json:
            with open(a.json) as fh:
                d = json.load(fh)
            line = d.get("risk_line")
            facts = {k: yn(d.get(k)) if not isinstance(d.get(k), bool) else d[k]
                     for k in ("backend", "frontend", "data_model", "api",
                               "prose_only", "story_ready")}
        else:
            line = a.risk_line
            facts = {"backend": yn(a.backend), "frontend": yn(a.frontend),
                     "data_model": yn(a.data_model), "api": yn(a.api),
                     "prose_only": yn(a.prose_only),
                     "story_ready": yn(a.story_ready)}
    except (OSError, ValueError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    triggers, present = parse_risk_line(line)
    out = derive(triggers, line_present=present, **facts)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
