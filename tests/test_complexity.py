"""The complexity gate of the implement pack. Needs git, npm and `pip install lizard==1.26.2`."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "stages/implement/scripts/complexity.py"


def nested(name, blocks):
    body = "".join(f"    if a > {i}:\n        if b > {i}:\n            a += 1\n" for i in range(blocks))
    return f"def {name}(a, b):\n{body}    return a\n\n\n"


class ComplexityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory(prefix="complexity tools ")

    @classmethod
    def tearDownClass(cls):
        cls.shared.cleanup()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="complexity ")
        self.addCleanup(temporary.cleanup)
        self.root, self.stage = Path(temporary.name) / "project", Path(temporary.name) / "stage"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write("app.py", nested("old", 6) + nested("small", 2))
        self.git("add", ".")
        self.git("-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-qm", "Fixture")
        self.write("app.py", nested("old", 7) + nested("small", 2))  # an uncommitted earlier part is the baseline
        self.env = {**os.environ, "AFM_STAGE_DIR": str(self.stage), "XDG_CACHE_HOME": self.shared.name}
        self.run_script("start", expected=0)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True).stdout

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def run_script(self, *args, expected):
        result = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.root, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        self.assertEqual(result.returncode, expected, result.stdout)
        return result.stdout

    def test_old_complexity_and_small_growth_pass(self):
        self.write("app.py", nested("old", 7).replace("return a", "return a if b else 0") + nested("small", 4))
        status = self.git("status", "--porcelain")
        self.assertIn("exceptions: 0", self.run_script("check", expected=0))
        self.assertEqual(self.git("status", "--porcelain"), status)
        self.assertFalse((self.stage / "complexity/returned.jsonl").exists())

    def test_growth_and_new_complex_functions_are_returned(self):
        self.write("app.py", nested("old", 8) + nested("small", 6))
        self.write("new.py", nested("fresh", 6))
        output = self.run_script("check", expected=1)
        for line in ("old: complexity 24 (was 21)", "small: complexity 18 (was 6)", "fresh: complexity 18 (new)"):
            self.assertIn(line, output)
        self.assertTrue((self.stage / "complexity/returned.jsonl").exists())

    def test_nested_functions_count_as_their_owner(self):
        inner = "".join("    " + line + "\n" for line in nested("inner", 6).strip().splitlines())
        self.write("nested.py", f"def owner(a, b):\n{inner}    return inner(a, b)\n")
        self.assertIn("owner: complexity 18 (new)", self.run_script("check", expected=1))

    def test_moved_functions_tests_and_generated_code_pass(self):
        self.write("app.py", nested("small", 2))
        self.write("moved.py", nested("old", 7))
        self.write("tests/helper.py", nested("helper", 9))
        self.write("generated.py", "# @generated\n" + nested("made", 9))
        self.run_script("check", expected=0)

    def test_copied_code_is_returned_unless_it_is_text(self):
        block = "".join(f"    total_{i} = first[{i}] * second[{i}] + {i}\n" for i in range(25))
        self.write("README.md", block + "\n---\n" + block)
        self.run_script("check", expected=0)
        self.write("one.py", "def one(first, second):\n" + block)
        self.write("two.py", "def two(first, second):\n" + block)
        self.assertIn("copied code", self.run_script("check", expected=1))

    def test_files_of_a_sibling_part_are_left_to_it(self):
        self.write("theirs.py", nested("theirs", 6))
        sibling = self.stage.parent / "sibling"
        sibling.mkdir()
        (sibling / "ledger.json").write_text(json.dumps({"units": [{"files": ["theirs.py", "shared.py"]}]}))
        self.run_script("check", expected=0)
        self.write("shared.py", nested("shared", 6))
        (self.stage / "ledger.json").write_text(json.dumps({"units": [{"files": ["shared.py"]}]}))
        output = self.run_script("check", expected=1)
        self.assertIn("shared: complexity 18 (new)", output)
        self.assertNotIn("theirs.py", output)

    def test_an_exception_needs_a_reviewer_and_covers_only_its_score(self):
        self.write("new.py", nested("fresh", 6))
        path = self.stage / "complexity/accepted.json"
        item = {"file": "new.py", "function": "fresh", "after": 18, "reason": "a table of protocol states"}
        path.write_text(json.dumps([item]))
        self.assertIn("needs a reason and the reviewer", self.run_script("check", expected=1))
        path.write_text(json.dumps([{**item, "reviewer": "task-1"}]))
        self.assertIn("exceptions: 1", self.run_script("check", expected=0))
        self.write("new.py", nested("fresh", 7))
        self.run_script("check", expected=1)

    def test_a_restart_keeps_the_baseline_and_zero_turns_the_check_off(self):
        self.write("new.py", nested("fresh", 6))
        self.run_script("start", expected=0)
        self.run_script("check", expected=1)
        self.run_script("check", "--limit", "0", expected=0)


if __name__ == "__main__":
    unittest.main()
