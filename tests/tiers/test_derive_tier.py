import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT = os.path.join(ROOT, "skills", "feature-factory", "derive-tier.py")

ALL_NO = ("Risk triggers: migration=no, new-dependency=no, auth-security=no, "
          "breaking-contract=no, tenant-isolation=no, secrets=no, "
          "environment-missing=no, money-movement=no, data-deletion=no")


def line(**yes):
    out = ALL_NO
    for k in yes:
        name = k.replace("_", "-")
        out = out.replace(f"{name}=no", f"{name}=yes")
    return out


def tier(risk_line=ALL_NO, **flags):
    args = [sys.executable, SCRIPT]
    if risk_line is not None:
        args += ["--risk-line", risk_line]
    for k, v in flags.items():
        args += ["--" + k.replace("_", "-"), v]
    p = subprocess.run(args, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class DeriveTier(unittest.TestCase):
    def test_tier0_prose_only_no_triggers(self):
        r = tier(prose_only="yes")
        self.assertEqual((r["tier"], r["base"]), (0, 0))

    def test_tier0_needs_no_trigger_of_any_kind(self):
        r = tier(line(new_dependency=True), prose_only="yes")
        self.assertNotEqual(r["tier"], 0)

    def test_tier0_not_claimed_when_a_builder_runs(self):
        self.assertEqual(tier(prose_only="yes", backend="yes")["tier"], 1 + 1)

    def test_not_prose_is_never_tier0(self):
        self.assertEqual(tier()["tier"], 2)

    def test_tier1_single_side_story_ready(self):
        self.assertEqual(tier(backend="yes", story_ready="yes")["tier"], 1)
        self.assertEqual(tier(frontend="yes", story_ready="yes")["tier"], 1)

    def test_tier1_needs_story_ready(self):
        self.assertEqual(tier(backend="yes")["tier"], 2)

    def test_both_builders_is_tier2(self):
        r = tier(backend="yes", frontend="yes", story_ready="yes")
        self.assertEqual(r["tier"], 2)

    def test_api_change_is_tier2(self):
        r = tier(backend="yes", api="yes", story_ready="yes")
        self.assertEqual(r["tier"], 2)

    def test_widening_triggers_stay_tier2(self):
        for t in ("new_dependency", "breaking_contract", "environment_missing"):
            r = tier(line(**{t: True}), backend="yes", story_ready="yes")
            self.assertEqual(r["tier"], 2, t)
            self.assertFalse(r["fell_through"], t)

    def test_tier3_triggers(self):
        for t in ("migration", "auth_security", "tenant_isolation",
                  "money_movement", "data_deletion", "secrets"):
            r = tier(line(**{t: True}), backend="yes", story_ready="yes")
            self.assertEqual(r["tier"], 3, t)

    def test_tier2_with_trigger_falls_through_to_3(self):
        r = tier(line(auth_security=True), backend="yes", frontend="yes")
        self.assertEqual((r["base"], r["tier"], r["fell_through"]), (2, 3, True))

    def test_schema_change_is_tier3_without_trigger_flag(self):
        r = tier(backend="yes", data_model="yes", story_ready="yes")
        self.assertEqual(r["tier"], 3)
        self.assertIn("schema", " ".join(r["reasons"]))

    def test_prose_only_with_money_trigger_is_tier3(self):
        self.assertEqual(tier(line(money_movement=True), prose_only="yes")["tier"], 3)

    def test_missing_line_fails_closed(self):
        r = tier(risk_line=None, prose_only="yes")
        self.assertEqual(r["tier"], 3)

    def test_line_missing_a_key_treats_it_as_yes(self):
        old = ("Risk triggers: migration=no, new-dependency=no, auth-security=no, "
               "breaking-contract=no, tenant-isolation=no, secrets=no, "
               "environment-missing=no")
        r = tier(old, prose_only="yes")
        self.assertEqual(r["tier"], 3)

    def test_json_input(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"risk_line": ALL_NO, "prose_only": True}, f)
        p = subprocess.run([sys.executable, SCRIPT, "--json", f.name],
                           capture_output=True, text=True)
        os.unlink(f.name)
        self.assertEqual(json.loads(p.stdout)["tier"], 0)

    def test_bad_json_file_exits_2(self):
        p = subprocess.run([sys.executable, SCRIPT, "--json", "/nonexistent"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
