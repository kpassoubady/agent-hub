import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HOOKS = os.path.join(ROOT, "hooks")
FIX = os.path.join(os.path.dirname(__file__), "fixtures")
PROJ = "/work/proj"
DRAFT = f"{PROJ}/.claude/feature-factory/save-rows/03-spec.md"


SANDBOX_HOME = tempfile.mkdtemp()


def put(path, text, mode="w"):
    with open(path, mode) as f:
        f.write(text)


def run(script, payload, cwd=None, env=None):
    p = subprocess.run([sys.executable, os.path.join(HOOKS, script)], input=payload if isinstance(payload, str) else json.dumps(payload),
                       capture_output=True, text=True, cwd=cwd, env={**os.environ, "HOME": SANDBOX_HOME, **(env or {})})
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

    def test_bad_input_fails_open_and_is_logged(self):
        self.assertEqual(run("agent-launch-gate.py", "not json"), (0, None))
        with open(os.path.join(SANDBOX_HOME, ".claude", "agent-hooks-errors.log")) as f:
            self.assertIn("JSONDecodeError", f.read())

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

    def test_draft_path_must_belong_to_the_session_project(self):
        def call(cwd):
            return run("agent-budget.py", {**write(DRAFT), "cwd": cwd})[1]
        self.assertFalse(denied(call(PROJ)))
        self.assertFalse(denied(call(f"{PROJ}/packages/api")))
        self.assertFalse(denied(call("/work")))
        self.assertTrue(denied(call("/other/project")))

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


import shutil
import time

CHECK = os.path.join(HOOKS, "agent-hooks-check.py")
FILES = ["agent-launch-gate.py", "agent-budget.py", "agent-watch.py", "agent-hooks.sha256"]
WIRED = {"hooks": {"PreToolUse": [
    {"matcher": "Agent", "hooks": [{"type": "command", "command": 'python3 "$HOME/.claude/hooks/agent-launch-gate.py" || exit 0'}]},
    {"matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash", "hooks": [{"type": "command", "command": 'python3 "$HOME/.claude/hooks/agent-budget.py" || exit 0'}]}]}}


class HooksCheck(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.dir = os.path.join(self.home, ".claude", "hooks")
        os.makedirs(self.dir)
        for f in FILES:
            shutil.copy(os.path.join(HOOKS, f), self.dir)
        put(os.path.join(self.home, ".claude", "settings.json"), json.dumps(WIRED))
        self.addCleanup(shutil.rmtree, self.home)

    def check(self, *args, env=None):
        p = subprocess.run([sys.executable, CHECK, "--project", self.home, "--json", *args], capture_output=True, text=True,
                           env={**os.environ, "HOME": self.home, **(env or {})})
        r = json.loads(p.stdout)
        return p.returncode, r["ok"], " | ".join(i["detail"] for i in r["items"] if not i["ok"])

    def test_repo_manifest_matches_the_scripts(self):
        with open(os.path.join(HOOKS, "agent-hooks.sha256")) as f:
            manifest = dict(l.split()[::-1] for l in f)
        import hashlib
        for name, digest in manifest.items():
            with open(os.path.join(HOOKS, name), "rb") as f:
                actual = hashlib.sha256(f.read()).hexdigest()
            self.assertEqual(actual, digest,
                             f"{name} changed: run python3 hooks/agent-hooks-check.py --write-manifest")

    def test_healthy_install_passes_including_hub_comparison(self):
        self.assertEqual(self.check("--hub", HOOKS), (0, True, ""))

    def test_missing_script_is_reported(self):
        os.remove(os.path.join(self.dir, "agent-budget.py"))
        code, ok, why = self.check()
        self.assertEqual((code, ok), (1, False))
        self.assertIn("agent-budget.py MISSING", why)

    def test_corrupted_script_is_reported(self):
        put(os.path.join(self.dir, "agent-launch-gate.py"), "\n# tampered\n", "a")
        self.assertIn("differs from the installed manifest", self.check()[2])

    def test_stale_copy_is_reported_against_the_hub(self):
        path = os.path.join(self.dir, "agent-watch.py")
        put(path, "\n# older edit\n", "a")
        import hashlib
        manifest = os.path.join(self.dir, "agent-hooks.sha256")
        with open(manifest) as f:
            lines = [l for l in f if "agent-watch.py" not in l]
        with open(path, "rb") as f:
            lines.append(f"{hashlib.sha256(f.read()).hexdigest()}  agent-watch.py\n")
        put(manifest, "".join(lines))
        self.assertEqual(self.check()[0], 0)
        self.assertIn("STALE", self.check("--hub", HOOKS)[2])

    def test_missing_manifest_is_reported(self):
        os.remove(os.path.join(self.dir, "agent-hooks.sha256"))
        self.assertIn("agent-hooks.sha256 missing", self.check()[2])

    def test_unwired_hooks_are_reported(self):
        put(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"hooks": {}}))
        why = self.check()[2]
        self.assertIn("agent-launch-gate.py NOT WIRED", why)
        self.assertIn("agent-budget.py NOT WIRED", why)

    def test_project_settings_count_as_wiring(self):
        put(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"hooks": {}}))
        os.makedirs(os.path.join(self.home, ".claude"), exist_ok=True)
        put(os.path.join(self.home, ".claude", "settings.local.json"), json.dumps(WIRED))
        self.assertEqual(self.check()[:2], (0, True))

    def test_error_window_is_not_shifted_by_a_dst_timezone(self):
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 23.5 * 3600))
        put(os.path.join(self.home, ".claude", "agent-hooks-errors.log"),
            json.dumps({"ts": ts, "script": "agent-budget.py", "error": "KeyError"}) + "\n")
        for tz in ("America/Los_Angeles", "Australia/Sydney"):
            self.assertIn("1 fail-open hook error", self.check(env={"TZ": tz})[2], tz)

    def test_missing_python3_is_reported(self):
        code, ok, why = self.check(env={"PATH": "/nonexistent"})
        self.assertEqual((code, ok), (1, False))
        self.assertIn("python3 not on PATH", why)

    def test_recent_hook_errors_are_reported(self):
        line = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "script": "agent-budget.py", "error": "KeyError"}
        put(os.path.join(self.home, ".claude", "agent-hooks-errors.log"), json.dumps(line) + "\n")
        self.assertIn("1 fail-open hook error", self.check()[2])
        old = dict(line, ts="2020-01-01T00:00:00Z")
        put(os.path.join(self.home, ".claude", "agent-hooks-errors.log"), json.dumps(old) + "\n")
        self.assertEqual(self.check()[:2], (0, True))


if __name__ == "__main__":
    unittest.main()
