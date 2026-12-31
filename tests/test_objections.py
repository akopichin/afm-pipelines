import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "stages/merge/scripts/open_objections.py"


def result(stage, verdict, reason="passed"):
    data = {"verdict": verdict, "reason": reason, "report_path": "/run/report.md"}
    return json.dumps({"type": "verify_result", "stage_id": stage, "data": data})


class ObjectionsTest(unittest.TestCase):
    def run_on(self, *lines):
        with tempfile.TemporaryDirectory() as run:
            Path(run, "notices.jsonl").write_text("\n".join(lines) + "\n", "utf-8")
            done = subprocess.run([sys.executable, "-B", SCRIPT, str(Path(run, "merge"))], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout

    def test_open_objection(self):
        output = self.run_on('{"type":"note","text":"a\u2028 \\"verify_result\\""}', '{"verify_result"', result("implement", "needs_changes", "first"),
                             result("implement", "needs_changes", "filter is lost"),
                             result("implement", "accepted_stalemate", "accepted"), result("docs", "pass"))
        self.assertIn("Stage implement: filter is lost\n  Full report: /run/report.md", output)
        self.assertNotIn("docs", output)

    def test_later_pass_closes_it(self):
        rounds = [result("implement", "needs_changes"), result("implement", "accepted_stalemate"), result("implement", "pass")]
        self.assertEqual(self.run_on(*rounds), "No open objections.\n")

    def test_no_checks(self):
        self.assertEqual(self.run_on("{}"), "No open objections.\n")


if __name__ == "__main__":
    unittest.main()
