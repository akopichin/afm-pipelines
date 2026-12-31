import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "stages/refine/scripts/check_split.py"
DELTA = "# Tags\n\n## ADDED\n### notes/NOTE-R04 Tags\nSee NOTE-R99.\n#### NOTE-S20 Saved\n\n## REMOVED\n### notes/NOTE-R05 Colors\nReason: unused\n"


def part(name, task, *after, template="implement"):
    return {"id": name, "template": template, "task": task, "depends_on": list(after)}


def join(*after):
    return part("integrate", "Check the parts", *after, template="integrate")


class SplitTest(unittest.TestCase):
    def check(self, stages, delta=DELTA):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "delta.md").write_text(delta, "utf-8")
            if stages is not None:
                text = stages if isinstance(stages, str) else json.dumps({"version": 1, "stages": stages})
                Path(folder, "stages.json").write_text(text, "utf-8")
            result = subprocess.run([sys.executable, "-B", SCRIPT, folder], capture_output=True, text=True)
        self.assertEqual(result.stderr, "")
        return result.returncode, result.stdout

    def accepted(self, *args, **kwargs):
        code, output = self.check(*args, **kwargs)
        self.assertEqual(code, 0, output)

    def refused(self, text, *args, **kwargs):
        code, output = self.check(*args, **kwargs)
        self.assertEqual(code, 1, output)
        self.assertIn(text, output)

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

    def test_damaged_file(self):
        self.refused("cannot read the plan", "{")
        self.refused("cannot read the plan", '{"stages": [1]}')


if __name__ == "__main__":
    unittest.main()
