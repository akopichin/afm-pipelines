import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "stages/refine/scripts/check_plan.py"
DELTA = "# Tags\n\n## ADDED\n### notes/NOTE-R04 Tags\nLike NOTE-R01.\n#### NOTE-S20 Saved\n\n## REMOVED\n### notes/NOTE-R05 Colors\nReason: unused\n"
SPEC = "- **NOTE-R01.** Text is required.\n- **NOTE-R05.** Notes have colors.\n"


def part(name, task, *after, template="implement"):
    return {"id": name, "template": template, "task": task, "depends_on": list(after)}


def join(*after):
    return part("integrate", "Check the parts", *after, template="integrate")


class PlanTest(unittest.TestCase):
    def check(self, stages, delta=DELTA, spec=SPEC, review=None, reviewer="none", brief=""):
        with tempfile.TemporaryDirectory() as run:
            project, folder = Path(run, "project"), Path(run, "refine")
            Path(project, "specs/notes").mkdir(parents=True)
            Path(run, "assistants/t-1a2b").mkdir(parents=True)
            folder.mkdir()
            if spec:
                Path(project, "specs/notes/spec.md").write_text(spec, "utf-8")
            if review is not None:
                Path(folder, "plan-review.md").write_text(review, "utf-8")
            Path(folder, "delta.md").write_text(delta, "utf-8")
            Path(folder, "brief.md").write_text(brief, "utf-8")
            if stages is not None:
                text = stages if isinstance(stages, str) else json.dumps({"version": 1, "stages": stages})
                Path(folder, "stages.json").write_text(text, "utf-8")
            result = subprocess.run([sys.executable, "-B", SCRIPT, folder, reviewer], cwd=project, capture_output=True, text=True)
        self.assertEqual(result.stderr, "")
        return result.returncode, result.stdout

    def accepted(self, *args, **kwargs):
        code, output = self.check(*args, **kwargs)
        self.assertEqual(code, 0, output)

    def refused(self, text, *args, **kwargs):
        code, output = self.check(*args, **kwargs)
        self.assertEqual(code, 1, output)
        self.assertIn(text, output)

    def test_a_used_rule_is_not_checked_again(self):
        rule = "## ADDED\n### notes/NOTE-R04 Tags\nAt most five tags.\n#### NOTE-S20 Limit\n- GIVEN six tags THEN an error. (NOTE-R04)\n"
        user = rule + "### notes/NOTE-R06 Import\nImport limits tags by NOTE-R04.\n"
        self.accepted(None, user, brief="- NOTE-S20: `notes/tags_test.go`\n- change the value in `notes/import_test.go`\n")
        self.refused("NOTE-S21 check again", None, user + "#### NOTE-S21 Import\n- GIVEN six tags THEN an error. (NOTE-R06, NOTE-R04)\n")
        self.refused("NOTE-S21 check again", None, user + "#### NOTE-S21 Import\n- GIVEN six tags THEN an error.\n")
        self.refused("plans tests for NOTE-R06", None, user, brief="- NOTE-R06: `notes/import_test.go`\n")
        # a rule of its own keeps its scenario
        self.accepted(None, user + "#### NOTE-S21 Empty file\n- GIVEN an empty file THEN an error. (NOTE-R06)\n")

    def test_good_plans(self):
        self.accepted([part("a", "NOTE-R04, NOTE-R05")])
        self.accepted([part("a", "NOTE-R04"), part("b", "NOTE-R05"), join("a", "b")])
        self.accepted([part("a", "NOTE-R04, leaves NOTE-R05 to b"), part("b", "NOTE-R05", "a"), join("b")])

    def test_no_plan_and_no_requirements(self):
        self.accepted(None)
        self.accepted([part("a", "Rename")], delta="# Rename\n\nNo behavior change: names only.\n")

    def test_empty_group(self):
        self.refused("nothing would be built", [])

    def test_missing_task(self):
        self.refused("`b` has no task", [part("a", "NOTE-R04 NOTE-R05"), part("b", " "), join("a", "b")])

    def test_lost_requirement(self):
        self.refused("NOTE-R05 of delta.md", [part("a", "NOTE-R04, NOTE-R051")])

    def test_integrate(self):
        parts = [part("a", "NOTE-R04"), part("b", "NOTE-R05", "a")]
        self.refused("exactly one `integrate`", parts)
        self.refused("does not wait for: b", [*parts, join("a")])

    def test_unknown_requirement(self):
        plan = [part("a", "NOTE-R04, NOTE-R05")]
        self.refused("NOTE-R72 is mentioned in delta.md but defined nowhere", plan, DELTA.replace("NOTE-R01", "NOTE-R72"))
        self.refused("NOTE-R72 is mentioned", None, DELTA.replace("NOTE-R01", "NOTE-R72"))
        self.accepted(plan, DELTA.replace("NOTE-R01", "CART-R72 of the cart service"))

    def test_section_of_a_requirement(self):
        plan = [part("a", "NOTE-R04, NOTE-R05")]
        self.refused("NOTE-R05 is REMOVED but no spec has it", plan, spec="- **NOTE-R01.** Text is required.\n")
        self.refused("NOTE-R04 is ADDED but the specs already have it", plan, spec=SPEC + "- **NOTE-R04.** Old rule.\n")
        self.accepted(plan, DELTA.replace("NOTE-R01", "others"), spec="")

    def test_review_before_approval(self):
        plan = [part("a", "NOTE-R04, NOTE-R05")]
        self.refused("no plan review", plan, reviewer="my-reviewer")
        self.refused("no plan review", plan, reviewer="my-reviewer", review="Reviewer t-9999: pass\n")
        self.accepted(plan, reviewer="my-reviewer", review="Reviewer t-1a2b: pass\n")

    def test_damaged_file(self):
        self.refused("cannot read the plan", "{")
        self.refused("cannot read the plan", '{"stages": [1]}')


if __name__ == "__main__":
    unittest.main()
