import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HOOKS = os.path.join(ROOT, "hooks")
FIX = os.path.join(os.path.dirname(__file__), "fixtures")
PROJ = "/work/proj"
DRAFT = f"{PROJ}/.claude/feature-factory/save-rows/03-spec.md"


def run(script, payload, cwd=None, env=None):
    p = subprocess.run([sys.executable, os.path.join(HOOKS, script)], input=payload if isinstance(payload, str) else json.dumps(payload),
                       capture_output=True, text=True, cwd=cwd, env={**os.environ, **(env or {})})
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None)


def agent_call(**extra):
    ti = {"description": "Write brief", "subagent_type": "spec-writer", "prompt": "x"}
    ti.update(extra)
    return {"tool_name": "Agent", "tool_input": ti, "cwd": "/nonexistent-dir-for-log"}


class LaunchGate(unittest.TestCase):
    def test_no_override_is_untouched(self):
        self.assertEqual(run("agent-launch-gate.py", agent_call()), (0, None))

    def test_model_and_effort_are_stripped(self):
        code, out = run("agent-launch-gate.py", agent_call(model="opus", effort="xhigh"))
        new = out["hookSpecificOutput"]["updatedInput"]
        self.assertEqual(code, 0)
        self.assertNotIn("model", new)
        self.assertNotIn("effort", new)
        self.assertEqual(new["prompt"], "x")
        self.assertEqual(new["subagent_type"], "spec-writer")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "allow")

    def test_valid_override_tag_passes_through(self):
        for reason in ("architecture", "security", "recovery-after-failure"):
            self.assertEqual(run("agent-launch-gate.py", agent_call(model="opus", description=f"Review [override: {reason}]")), (0, None))

    def test_unlisted_reason_is_stripped(self):
        _, out = run("agent-launch-gate.py", agent_call(model="opus", description="Write brief [override: faster]"))
        self.assertNotIn("model", out["hookSpecificOutput"]["updatedInput"])

    def test_only_hub_agent_types_are_gated_by_default(self):
        for t in ("Explore", "general-purpose", "my-own-agent"):
            self.assertEqual(run("agent-launch-gate.py", agent_call(subagent_type=t, model="haiku")), (0, None), t)
        _, out = run("agent-launch-gate.py", agent_call(subagent_type="validator", model="opus"))
        self.assertNotIn("model", out["hookSpecificOutput"]["updatedInput"])

    def test_scope_can_be_widened_or_replaced_by_env(self):
        _, out = run("agent-launch-gate.py", agent_call(subagent_type="Explore", model="haiku"), env={"AGENT_GATE_TYPES": "*"})
        self.assertNotIn("model", out["hookSpecificOutput"]["updatedInput"])
        self.assertEqual(run("agent-launch-gate.py", agent_call(model="opus"), env={"AGENT_GATE_TYPES": "validator"}), (0, None))

    def test_other_tools_and_bad_input_fail_open(self):
        self.assertEqual(run("agent-launch-gate.py", {"tool_name": "Read", "tool_input": {"model": "opus"}}), (0, None))
        self.assertEqual(run("agent-launch-gate.py", "not json"), (0, None))


def write(path, agent="spec-writer", tool="Write"):
    return {"tool_name": tool, "agent_type": agent, "tool_input": {"file_path": path}}


def denied(out):
    return bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"


class BudgetHook(unittest.TestCase):
    def test_draft_path_allowed(self):
        code, out = run("agent-budget.py", write(DRAFT))
        self.assertEqual((code, out["hookSpecificOutput"]["permissionDecision"]), (0, "allow"))

    def test_other_paths_denied(self):
        for path in (f"{PROJ}/src/app.ts", f"{PROJ}/.claude/feature-factory/save-rows/02-story.md",
                     f"{PROJ}/.claude/feature-factory/save-rows/03-spec.md.bak", f"{PROJ}/03-spec.md",
                     f"{PROJ}/.claude/feature-factory/a/b/03-spec.md",
                     f"{PROJ}/.claude/feature-factory/x/../../../src/app.ts",
                     f"{PROJ}/.claude/feature-factory/x/../../../03-spec.md", "", "relative/03-spec.md"):
            self.assertTrue(denied(run("agent-budget.py", write(path))[1]), path)

    def test_other_tools_denied(self):
        for tool in ("Edit", "MultiEdit", "NotebookEdit", "Bash"):
            self.assertTrue(denied(run("agent-budget.py", write(DRAFT, tool=tool))[1]), tool)

    def test_unrestricted_callers_untouched(self):
        self.assertEqual(run("agent-budget.py", write(f"{PROJ}/src/app.ts", agent="backend-builder")), (0, None))
        self.assertEqual(run("agent-budget.py", {"tool_name": "Write", "tool_input": {"file_path": f"{PROJ}/src/a.ts"}}), (0, None))
        self.assertEqual(run("agent-budget.py", "not json"), (0, None))


def watch(fixture, *args):
    p = subprocess.run([sys.executable, os.path.join(HOOKS, "agent-watch.py"), os.path.join(FIX, fixture), "--json", *args],
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


class Watchdog(unittest.TestCase):
    def test_incident_replay_is_flagged_by_minute_15(self):
        for minute in (4, 5, 10, 15):
            code, r = watch("spec-writer-opus-stall.jsonl", "--asof-minute", str(minute))
            self.assertEqual(code, 2, minute)
            self.assertIn("stall", {f["level"] for f in r["findings"]}, minute)

    def test_first_stall_is_detected_at_three_minutes_of_silence(self):
        _, r = watch("spec-writer-opus-stall.jsonl", "--asof-minute", "3")
        self.assertNotIn("stall", {f["level"] for f in r["findings"]})
        _, r = watch("spec-writer-opus-stall.jsonl", "--asof-minute", "4")
        self.assertIn("still waiting", " ".join(f["msg"] for f in r["findings"]))

    def test_full_incident_numbers_match_the_verified_transcript(self):
        code, r = watch("spec-writer-opus-stall.jsonl")
        self.assertEqual((code, r["tool_calls"], r["api_requests"], r["responses"], r["output_tokens"]), (2, 82, 54, 40, 66847))
        self.assertEqual(r["tools"], {"Read": 48, "Grep": 29, "Glob": 5})
        self.assertEqual((r["model"], r["effort"], r["budget_min"], r["elapsed_min"]), ("claude-opus-5-5", "xhigh", 15, 56.0))
        self.assertIn("over", {f["level"] for f in r["findings"]})

    def test_healthy_runs_are_quiet(self):
        for fx in ("researcher-healthy.jsonl", "spec-writer-sonnet-capped.jsonl"):
            code, r = watch(fx)
            self.assertEqual((code, r["findings"], r["unanswered_requests"]), (0, [], 0), fx)

    def test_real_transcript_if_present(self):
        hits = glob.glob(os.path.expanduser("~/.claude/projects/*/*/subagents/agent-aeecdaa056fa86343.jsonl"))
        if not hits:
            self.skipTest("original transcript not on this machine")
        p = subprocess.run([sys.executable, os.path.join(HOOKS, "agent-watch.py"), hits[0], "--json", "--asof-minute", "15"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
