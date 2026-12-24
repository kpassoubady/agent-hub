import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills/feature-factory/segment-approval.py"
spec = importlib.util.spec_from_file_location("segment_approval", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

QUIET = "Risk triggers: migration: no, auth-security: no"
STOPS = "Risk triggers: migration: yes, auth-security: no"


class SegmentApprovalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = str(Path(tmp.name) / "approvals.json")
        self.batch = {"s1": (QUIET, 1), "s2": (QUIET, 2), "s3": (STOPS, 3)}
        for story, (line, tier) in self.batch.items():
            self.run_cmd("record", story, line, tier, "--file", "lib/a.ts",
                         "--decision", "Q1", "--approved-at", "2026-12-23")

    def run_cmd(self, command, story, line, tier, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mod.main([command, "--state", self.state, "--story", story,
                             "--risk-line", line, "--tier", str(tier), *extra])
        return code, out.getvalue()

    def check(self, story, line=None, tier=None, *extra):
        base_line, base_tier = self.batch[story]
        extra = extra or ("--file", "lib/a.ts", "--decision", "Q1")
        return self.run_cmd("check", story, line or base_line, tier or base_tier, *extra)

    def test_batch_with_one_stop_on_brief_does_not_pause_again(self):
        self.assertEqual([self.check(s)[0] for s in self.batch], [0, 0, 0])

    def test_material_change_re_stops_only_that_story(self):
        code, out = self.check("s2", "Risk triggers: auth-security: yes", 3)
        self.assertEqual(code, 3)
        self.assertIn("new risk trigger: auth-security", out)
        self.assertEqual([self.check("s1")[0], self.check("s3")[0]], [0, 0])

    def test_scope_and_decision_changes_are_material(self):
        self.assertEqual(self.check("s1", None, None, "--file", "lib/b.ts")[0], 3)
        self.assertEqual(self.check("s1", None, None, "--decision", "Q2")[0], 3)

    def test_fewer_triggers_and_files_are_not_material(self):
        self.assertEqual(self.check("s3", QUIET, 2, "--file", "lib/a.ts")[0], 0)

    def test_story_edit_is_material_but_status_marker_is_not(self):
        story = Path(self.state).with_name("02-story.md")
        story.write_text("AC1 shows the total\n")
        args = ("--story-file", str(story))
        self.run_cmd("record", "s4", QUIET, 1, *args, "--approved-at", "2026-12-23")
        story.write_text("AC1 shows the total\nSTATUS: APPROVED\n")
        self.assertEqual(self.run_cmd("check", "s4", QUIET, 1, *args)[0], 0)
        story.write_text("AC1 shows the total\nAC2 sends email\n")
        self.assertEqual(self.run_cmd("check", "s4", QUIET, 1, *args)[0], 3)

    def test_fails_closed(self):
        self.assertEqual(self.run_cmd("check", "nobody", QUIET, 1)[0], 2)
        self.assertEqual(self.check("s1", "Risk triggers:")[0], 3)
        Path(self.state).write_text("{")
        self.assertEqual(self.check("s1")[0], 2)

    def test_approval_record_is_cited_for_the_pr_body(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["cite", "--state", self.state]), 0)
        self.assertIn("## Approval record", out.getvalue())
        self.assertIn("- s3: approved 2026-12-23 in the segment approval; "
                      "Tier 3; triggers: migration", out.getvalue())


if __name__ == "__main__":
    unittest.main()
