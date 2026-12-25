"""Regression checks for pipeline evidence, isolation and app ownership."""

import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import runpy
from unittest.mock import patch


HELPER = (Path(__file__).resolve().parents[1] / "scripts" / "helper.py").resolve()


sys.path.insert(0, str(HELPER.parent))


class PipelineCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="pipeline test ")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "project with spaces"
        self.root.mkdir()
        self.run = self.root / "unignored runtime" / "run"
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.git("config", "user.name", "Pipeline test")
        self.git("config", "user.email", "pipeline@example.invalid")
        (self.root / "source.txt").write_text("original\n")
        (self.root / ".gitignore").write_text("ignored.txt\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Initial fixture")
        self.invoke("init", "--run-dir", str(self.run), expected=0)
        self.project = {"schema_version": 1, "base_branch": "main", "environment_id": "test-environment-v1",
                        "input_paths": [], "spec": {"skip_reason": "Test fixture"}, "live": {"required": True, "reason": "changed executable behavior"},
                        "checks": {name: {"commands": [], "skip_reason": "fixture"}
                                   for name in ["implement", "docs", "final"]}}
        self.save_contract()

    def git(self, *argv):
        return subprocess.check_output(["git", "-C", str(self.root), *argv], stderr=subprocess.PIPE).decode().strip()

    def invoke(self, *argv, expected=None):
        result = subprocess.run([sys.executable, str(HELPER), *argv], cwd=self.root,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        if expected is not None:
            self.assertEqual(result.returncode, expected, result.stdout)
        return result

    def save_contract(self):
        path = self.run / "plan" / "project.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.project))

    def command(self, code, timeout=10):
        self.project["checks"]["implement"] = {"commands": [
            {"argv": [sys.executable, "-c", code], "timeout": timeout}]}
        self.save_contract()

    def current_identity(self):
        return json.loads(self.invoke("identity", expected=0).stdout)

    def write_live(self, **updates):
        stage = self.run / "live-run"
        stage.mkdir(exist_ok=True)
        (stage / "observations.txt").write_text("Actual observations\n")
        result = dict(self.current_identity(), verdict="PASS", decision="continue",
                      reason="Observed the required result", evidence=["observations.txt"])
        result.update(updates)
        (stage / "result.json").write_text(json.dumps(result))

    def acceptance_contract(self, mode="none"):
        ui = mode != "none"
        self.project.update(schema_version=2, acceptance={
            "interfaces": ["ui" if ui else "api"], "reason": "Changed observable behavior",
            "ui": {"mode": mode, "reason": "Affected interaction" if ui else "Backend only",
                   "surfaces": ["People drawer at 390"] if ui else [],
                   "references": ["approved-prototype.png"] if mode == "prototype" else []},
            "criteria": [{"id": "L1", "requirement": "R1", "interface": "ui" if ui else "api",
                          "action": "Open drawer" if ui else "POST command twice",
                          "expected": "Focus inside" if ui else "One job",
                          "evidence_kind": "measurement" if ui else "network"}]})
        self.save_contract()

    def accepted_live(self, **updates):
        self.write_live()
        path = self.run / "live-run/result.json"
        result = json.loads(path.read_text())
        row = dict(self.current_identity(), id="L1", status="PASS", observed="Expected state observed",
                   evidence_kind=self.project["acceptance"]["criteria"][0]["evidence_kind"],
                   evidence=["observations.txt"])
        result.update(criteria=[row], repairs=[], pending_work=[])
        result.update(updates)
        path.write_text(json.dumps(result))
        return path, result


class PipelineTests(PipelineCase):
    def test_ci_final_tracks_the_latest_attempt_and_exact_candidate(self):
        sha = self.git("rev-parse", "HEAD")
        group = dict(source="github-actions", repository="owner/repo", workflow="ci.yml",
                     branch="feature/candidate", required_jobs=["Test", "Build"])
        self.project["checks"]["final"] = group
        self.save_contract()
        self.assertEqual(self.invoke("final-source", expected=0).stdout.strip(), "github-actions")
        run = dict(id=123, run_number=10, run_attempt=2, event="push", head_sha=sha,
                   path=".github/workflows/ci.yml", head_branch=group["branch"],
                   repository={"full_name": group["repository"]}, head_repository={"full_name": group["repository"]},
                   html_url="https://example.invalid/run", status="completed", conclusion="success")
        jobs = [dict(id=i, name=name, run_id=123, run_attempt=2, head_sha=sha,
                     status="completed", conclusion="success", html_url=f"https://example.invalid/jobs/{i}")
                for i, name in enumerate(group["required_jobs"], 1)]
        fixture = Path(self.temporary.name)
        gh = fixture / "gh"
        gh.write_text("#!" + sys.executable + "\n" + """import json, sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
url = urlsplit(sys.argv[-1])
assert sys.argv[1:6] == ['api', '--hostname', 'github.com', '--paginate', '--slurp']
if url.path == 'repos/owner/repo/actions/workflows/ci.yml/runs':
    query = parse_qs(url.query)
    assert query['event'] == ['push'] and query['branch'] == ['feature/candidate']
    file = 'runs.json'
else:
    assert url.path == 'repos/owner/repo/actions/runs/123/attempts/2/jobs'
    file = 'jobs.json'
print((Path(__file__).parent / file).read_text())
""")
        gh.chmod(0o755)
        def responses(latest, rows):
            (fixture / "runs.json").write_text(json.dumps([{"workflow_runs": [dict(run, run_attempt=1), latest]}]))
            (fixture / "jobs.json").write_text(json.dumps([{"jobs": [j]} for j in rows]))

        args = ("--group", "final", "--stage", "merge")
        local_failure = self.run / "merge/checks-final.json"
        local_failure.parent.mkdir()
        local_failure.write_text('{"passed":false}')
        with patch.dict(os.environ, PATH=str(fixture) + os.pathsep + os.environ["PATH"]):
            responses(run, jobs)
            self.invoke("checks", *args, expected=0)
            self.invoke("receipt", *args, expected=0)
            recorded = json.loads((self.run / "merge/checks-final-ci.json").read_text())
            self.assertEqual((recorded["sha"], recorded["attempt"], recorded["url"]), (sha, 2, run["html_url"]))
            self.assertEqual(recorded["jobs"][1]["html_url"], jobs[1]["html_url"])
            for change, rows in [
                    ({"head_sha": "0" * 40}, jobs), ({"repository": {"full_name": "other/repo"}}, jobs),
                    ({"path": ".github/workflows/other.yml"}, jobs), ({"status": "in_progress"}, jobs),
                    ({"conclusion": "cancelled"}, jobs), ({}, jobs[:1]),
                    ({}, [jobs[0], dict(jobs[1], conclusion="skipped")]),
                    ({}, [jobs[0], dict(jobs[1], run_attempt=1)])]:
                with self.subTest(change=change, rows=rows):
                    responses(dict(run, **change), rows)
                    self.invoke("receipt", *args, expected=1)
                    self.invoke("checks", *args, expected=1)
            responses(run, jobs)
            self.invoke("checks", *args, expected=0)
            self.git("commit", "--allow-empty", "-qm", "New candidate with identical tree")
            self.invoke("receipt", *args, expected=1)
            self.invoke("checks", *args, expected=1)
            self.assertEqual(local_failure.read_text(), '{"passed":false}')
            self.assertTrue(list((self.run / "merge/checks/history").glob("*-checks-final-ci.json")))

    def test_ci_contract_rejects_ambiguous_sources(self):
        group = dict(source="github-actions", repository="owner/repo", workflow="ci.yml",
                     branch="feature/candidate", required_jobs=["Test"])
        for extra in ({"commands": []}, {"source": "unknown"}, {"branch": "main"},
                      {"required_jobs": []}, {"required_jobs": ["Test", "Test"]}):
            with self.subTest(extra=extra):
                self.project["checks"]["final"] = dict(group, **extra)
                self.save_contract()
                self.invoke("final-source", expected=1)

    def test_backend_acceptance_needs_no_ui_artifacts(self):
        self.acceptance_contract()
        self.invoke("ui-gate", expected=0)
        self.accepted_live()
        self.invoke("live-gate", expected=0)

    def test_many_criteria_share_hashing_but_detect_concurrent_edits(self):
        self.acceptance_contract()
        first = self.project["acceptance"]["criteria"][0]
        self.project["acceptance"]["criteria"] = [dict(first, id="L" + str(i)) for i in range(96)]
        self.save_contract()
        path, result = self.accepted_live()
        result["criteria"] = [dict(result["criteria"][0], id=c["id"])
                              for c in self.project["acceptance"]["criteria"]]
        path.write_text(json.dumps(result))
        module = runpy.run_path(str(HELPER))
        namespace = module["live_gate"].__globals__
        fingerprint = namespace["fingerprint"]
        calls = []

        def measured(*args, **kwargs):
            calls.append(1)
            return fingerprint(*args, **kwargs)

        with patch.dict(namespace, binding=lambda: (self.root, self.run), fingerprint=measured):
            self.assertEqual(module["live_gate"](None), 0)
        self.assertEqual(len(calls), 2)
        original = namespace["validate_live"]

        def concurrent_edit(*args):
            code = original(*args)
            (self.root / "source.txt").write_text("edited during validation")
            return code

        with patch.dict(namespace, binding=lambda: (self.root, self.run), validate_live=concurrent_edit):
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                module["live_gate"](None)

    def test_batch_identities_match_individual_criteria(self):
        self.acceptance_contract()
        (self.root / "other.txt").write_text("other input")
        first = self.project["acceptance"]["criteria"][0]
        first["input_paths"] = ["source.txt"]
        self.project["acceptance"]["criteria"].append(dict(first, id="L2", input_paths=["other.txt"]))
        self.save_contract()
        batch = json.loads(self.invoke("identity", "--criteria", expected=0).stdout)
        for cid in ["L1", "L2"]:
            self.assertEqual(batch[cid], json.loads(self.invoke("identity", "--criterion", cid, expected=0).stdout))

    def test_commands_reuse_only_unchanged_inputs_with_original_logs(self):
        counts = [self.run / "backend-count", self.run / "ui-count"]
        (self.root / "ui.css").write_text("initial")
        commands = []
        for count, scope in zip(counts, ["source.txt", "ui.css"]):
            code = "from pathlib import Path; p=Path(" + repr(str(count)) + "); " + \
                   "p.write_text(str(int(p.read_text()) + 1 if p.exists() else 1))"
            commands.append({"argv": [sys.executable, "-c", code], "input_paths": [scope]})
        self.project["checks"]["implement"] = {"commands": commands}
        self.save_contract()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        receipt = self.run / "implement/checks-implement.json"
        first = json.loads(receipt.read_text())
        (self.root / "ui.css").write_text("changed CSS without a commit")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        second = json.loads(receipt.read_text())
        self.assertEqual([p.read_text() for p in counts], ["1", "2"])
        self.assertEqual(first["commands"][0]["log"], second["commands"][0]["log"])
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=0)
        Path(first["commands"][0]["log"]).unlink()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.assertEqual([p.read_text() for p in counts], ["2", "2"])
        self.project["environment_id"] = "new-toolchain"
        self.save_contract()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.assertEqual([p.read_text() for p in counts], ["3", "3"])
        self.invoke("checks", "--group", "implement", "--stage", "implement", "--fresh", expected=0)
        self.assertEqual([p.read_text() for p in counts], ["4", "4"])

    def test_failure_never_cached_and_successful_prefix_survives_retry(self):
        count = self.run / "prefix-count"
        flag = self.run / "fail-once"
        code = "from pathlib import Path; p=Path(" + repr(str(count)) + "); " + \
               "p.write_text(str(int(p.read_text()) + 1 if p.exists() else 1))"
        failure = "from pathlib import Path; p=Path(" + repr(str(flag)) + "); " + \
                  "failed=not p.exists(); p.touch(); raise SystemExit(23 if failed else 0)"
        self.project["checks"]["implement"] = {"commands": [
            {"argv": [sys.executable, "-c", code]}, {"argv": [sys.executable, "-c", failure]}]}
        self.save_contract()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=23)
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.assertEqual(count.read_text(), "1")

    def test_final_checks_always_execute_and_reject_command_scopes(self):
        count = self.run / "final-count"
        self.command("from pathlib import Path; p=Path(" + repr(str(count)) + "); "
                     "p.write_text(str(int(p.read_text()) + 1 if p.exists() else 1))")
        self.project["checks"]["final"] = self.project["checks"]["implement"]
        self.save_contract()
        for _ in range(2):
            self.invoke("checks", "--group", "final", "--stage", "commit", expected=0)
        self.assertEqual(count.read_text(), "2")
        self.project["checks"]["final"]["commands"][0]["input_paths"] = ["source.txt"]
        self.save_contract()
        self.invoke("identity", expected=1)

    def test_failed_fresh_rerun_invalidates_earlier_cached_success(self):
        flag = self.run / "external-failure"
        self.command("from pathlib import Path; raise SystemExit(23 if Path(" + repr(str(flag)) + ").exists() else 0)")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        flag.touch()
        self.invoke("checks", "--group", "implement", "--stage", "implement", "--fresh", expected=23)
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=23)

    def test_live_gate_rejects_partial_stale_or_unsupported_acceptance(self):
        self.acceptance_contract("behavior")
        for mutation in [lambda r: r.update(criteria=[]),
                         lambda r: r["criteria"].append(r["criteria"][0]),
                         lambda r: r["criteria"][0].update(status="NOT_RUN"),
                         lambda r: r["criteria"][0].update(status="FAIL"),
                         lambda r: r["criteria"][0].update(observed=""),
                         lambda r: r["criteria"][0].update(tree="older-build"),
                         lambda r: r["criteria"][0].update(evidence_kind="network"),
                         lambda r: r["criteria"][0].update(evidence=["missing.png"]),
                         lambda r: r.update(pending_work=["repair-L1"]),
                         lambda r: r.update(repairs=[{"id": "F1", "status": "pending"}])]:
            path, result = self.accepted_live()
            mutation(result)
            path.write_text(json.dumps(result))
            self.invoke("live-gate", expected=1)

    def test_waiver_is_scoped_and_cannot_be_called_pass(self):
        self.acceptance_contract()
        path, result = self.accepted_live()
        row = result["criteria"][0]
        row.update(status="WAIVED", reason="User accepted the recorded limitation")
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=1)
        authorization = path.parent / "user-direction.json"
        authorization.write_text(json.dumps({"author": "user", "body": "Accept R1 limitation"}))
        row["authorization_file"] = authorization.name
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=1)
        result["verdict"] = "ACCEPTED_WITH_EXCEPTIONS"
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=0)

    def test_ui_preview_is_required_and_prototype_needs_reference_capture(self):
        self.acceptance_contract("prototype")
        self.invoke("ui-gate", expected=1)
        stage = self.run / "implement"
        stage.mkdir(exist_ok=True)
        (stage / "actual.png").write_bytes(b"actual screenshot fixture")
        preview = dict(self.current_identity(), surfaces=[{
            "surface": "People drawer at 390", "observed": "Compared selected state",
            "evidence": ["actual.png"]}])
        path = stage / "ui-preview.json"
        path.write_text(json.dumps(preview))
        self.invoke("ui-gate", expected=1)
        (stage / "reference.png").write_bytes(b"reference screenshot fixture")
        preview["surfaces"][0]["reference_evidence"] = ["reference.png"]
        path.write_text(json.dumps(preview))
        self.invoke("ui-gate", expected=0)
        (self.root / "source.txt").write_text("changed product")
        self.invoke("ui-gate", expected=1)

    def test_scoped_evidence_reuses_only_declared_inputs_and_environment(self):
        self.acceptance_contract()
        self.project["live"]["input_paths"] = ["source.txt"]
        self.project["checks"]["implement"]["input_paths"] = ["source.txt"]
        self.save_contract()
        live_identity = json.loads(self.invoke("identity", "--live", expected=0).stdout)
        self.accepted_live(tree=live_identity["tree"])
        path = self.run / "live-run/result.json"
        result = json.loads(path.read_text())
        result["criteria"][0].update(live_identity)
        path.write_text(json.dumps(result))
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        (self.root / "README.md").write_text("documentation change")
        self.invoke("live-gate", expected=0)
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=0)
        (self.root / "source.txt").write_text("changed product")
        self.invoke("live-gate", expected=1)
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=1)

    def test_criterion_input_scopes_require_reexecution_only_for_affected_observations(self):
        self.acceptance_contract()
        (self.root / "other.txt").write_text("second product input")
        first = self.project["acceptance"]["criteria"][0]
        first["input_paths"] = ["source.txt"]
        self.project["acceptance"]["criteria"].append(dict(first, id="L2", input_paths=["other.txt"]))
        self.save_contract()
        path, result = self.accepted_live()
        result["criteria"].append(dict(result["criteria"][0], id="L2"))
        for row in result["criteria"]:
            row.update(json.loads(self.invoke("identity", "--criterion", row["id"], expected=0).stdout))
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=0)
        (self.root / "other.txt").write_text("changed second product")
        result.update(self.current_identity())
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=1)
        result["criteria"][1].update(json.loads(self.invoke("identity", "--criterion", "L2", expected=0).stdout))
        result["criteria"][1]["observed"] = "Re-executed L2 after product change"
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=0)

    def test_nonexecutable_v2_contract_has_no_live_or_ui_obligations(self):
        self.acceptance_contract()
        self.project["live"] = {"required": False, "reason": "Documentation only"}
        self.project["acceptance"].update(interfaces=["docs"], criteria=[])
        self.save_contract()
        self.write_live(verdict="NOT_APPLICABLE", criteria=[], repairs=[], pending_work=[])
        self.invoke("live-gate", expected=0)
        self.invoke("ui-gate", expected=0)

    def test_prepare_generates_before_checks_and_does_not_repeat_the_suite(self):
        count = self.run / "suite-count"
        self.command("from pathlib import Path; p=Path(" + repr(str(count)) + "); "
                     "p.write_text(str(int(p.read_text()) + 1 if p.exists() else 1))")
        self.project["checks"]["implement"]["prepare"] = [{
            "argv": [sys.executable, "-c", "from pathlib import Path; Path('generated.txt').write_text('bundle')"]}]
        self.save_contract()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=1)
        self.assertFalse(count.exists())
        self.invoke("prepare", "--group", "implement", "--stage", "implement", expected=0)
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=0)
        self.assertEqual(count.read_text(), "1")
        (self.root / "source.txt").write_text("new candidate")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=1)

    def test_attempt_logs_survive_later_checks(self):
        self.command("print('first failure'); raise SystemExit(23)")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=23)
        path = self.run / "implement/checks-implement.json"
        old = json.loads(path.read_text())
        self.command("print('success')")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.assertIn("first failure", Path(old["commands"][0]["log"]).read_text())
        self.assertTrue(list((path.parent / "checks/history").glob("*.json")))

    def test_contract_rejects_missing_criteria_invalid_routing_and_unbounded_scopes(self):
        for change in [lambda d: d["acceptance"].update(criteria=[]),
                       lambda d: d["acceptance"]["ui"].update(mode="visual"),
                       lambda d: d["live"].update(input_paths=[]),
                       lambda d: d["live"].update(input_paths=["../other"]),
                       lambda d: d["checks"]["final"].update(input_paths=["source.txt"])]:
            self.acceptance_contract()
            change(self.project)
            self.save_contract()
            self.invoke("identity", expected=1)
        self.acceptance_contract("behavior")
        self.project["live"]["required"] = False
        self.project["acceptance"]["criteria"] = []
        self.save_contract()
        self.invoke("identity", expected=1)

    def test_command_failure_and_full_log_survive_output_budget(self):
        self.command("print('evidence\\n' * 1000); raise SystemExit(23)")
        result = self.invoke("checks", "--group", "implement", "--stage", "implement", expected=23)
        receipt = json.loads((self.run / "implement/checks-implement.json").read_text())
        self.assertFalse(receipt["passed"])
        self.assertEqual(receipt["commands"][0]["exit_code"], 23)
        self.assertEqual(Path(receipt["commands"][0]["log"]).read_text().count("evidence"), 1000)
        self.assertLess(len(result.stdout), 5000)

    def test_shell_pipeline_preserves_failure(self):
        self.project["checks"]["implement"] = {"commands": [
            {"argv": ["bash", "-o", "pipefail", "-c", "false | tail -n 1"]}]}
        self.save_contract()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=1)

    def test_receipt_accepts_same_content_after_commit_but_rejects_new_edits(self):
        self.command("print('checked')")
        (self.root / "source.txt").write_text("changed\n")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.git("add", "source.txt")
        self.git("commit", "-qm", "Commit verified content")
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=0)
        (self.root / "new source.txt").write_text("new input\n")
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=1)

    def test_ignored_declared_inputs_and_contract_changes_invalidate_receipts(self):
        (self.root / "ignored.txt").write_text("dependency v1")
        self.project["input_paths"] = ["ignored.txt"]
        self.command("print('checked')")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        (self.root / "ignored.txt").write_text("dependency v2")
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=1)
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        self.project["environment_id"] = "test-environment-v2"
        self.save_contract()
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=1)

    def test_check_that_mutates_source_is_not_accepted(self):
        self.command("from pathlib import Path; Path('source.txt').write_text('formatted')")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=1)
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)

    def test_timeout_stops_owned_command_and_records_failure(self):
        self.command("import time; time.sleep(30)", timeout=0.1)
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=124)
        receipt = json.loads((self.run / "implement/checks-implement.json").read_text())
        self.assertFalse(receipt["passed"])
        self.assertEqual(receipt["commands"][0]["exit_code"], 124)
        self.assertLess(receipt["commands"][0]["process_exit_code"], 0)

    def test_skip_requires_a_reason_and_missing_executables_fail(self):
        self.project["checks"]["implement"] = {"commands": []}
        self.save_contract()
        self.invoke("identity", expected=1)
        self.project["checks"]["implement"] = {"commands": [{"argv": ["/missing-pipeline-command"]}]}
        self.save_contract()
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=127)

    def test_reuse_requires_the_same_group_and_inputs(self):
        self.command("print('checked')")
        self.invoke("checks", "--group", "implement", "--stage", "implement", expected=0)
        receipt = self.run / "implement/checks-implement.json"
        result = self.invoke("checks", "--group", "implement", "--stage", "merge", "--reuse", str(receipt), expected=0)
        self.assertIn("reused", result.stdout)
        (self.root / "source.txt").write_text("new content")
        result = self.invoke("checks", "--group", "implement", "--stage", "merge", "--reuse", str(receipt), expected=0)
        self.assertNotIn("reused", result.stdout)

    def test_live_failure_retry_and_fabricated_override_cannot_release_gate(self):
        self.write_live(verdict="FAIL", decision="retry")
        self.invoke("live-gate", expected=1)
        stage = self.run / "live-run"
        identity = self.current_identity()
        (stage / "autonomous_execution.q1.question.json").write_text(json.dumps(
            {"id": "q1", "question": "Recorded failure: " + identity["tree"] + " " + identity["contract_sha256"],
             "options": ["Retry after a fix", "Override: continue with this recorded failure"]}))
        answer = stage / "autonomous_execution.q1.answer.json"
        answer.write_text(json.dumps({"id": "q1", "from_options": True, "answer": "Retry after a fix"}))
        self.write_live(verdict="FAIL", decision="override", answer_file=answer.name)
        self.invoke("live-gate", expected=1)
        answer.write_text(json.dumps({"id": "q1", "from_options": True,
                                      "answer": "Override: continue with this recorded failure"}))
        self.invoke("live-gate", expected=0)
        (self.root / "source.txt").write_text("another version")
        self.write_live(verdict="FAIL", decision="override", answer_file=answer.name)
        self.invoke("live-gate", expected=1)
        self.write_live(verdict="FAIL", decision="override", answer_file="../other.answer.json")
        self.invoke("live-gate", expected=1)

    def test_live_evidence_must_exist_and_match_current_inputs(self):
        self.write_live()
        self.invoke("live-gate", expected=0)
        (self.run / "live-run/observations.txt").unlink()
        self.invoke("live-gate", expected=1)
        self.write_live()
        (self.root / "source.txt").write_text("changed after acceptance")
        self.invoke("live-gate", expected=1)

    def test_live_skip_must_have_been_declared_in_contract(self):
        self.write_live(verdict="NOT_APPLICABLE")
        self.invoke("live-gate", expected=1)
        self.project["live"] = {"required": False, "reason": "documentation-only change"}
        self.save_contract()
        self.write_live(verdict="NOT_APPLICABLE")
        self.invoke("live-gate", expected=0)

    def test_run_artifacts_do_not_invalidate_evidence_even_without_gitignore(self):
        before = self.current_identity()
        (self.run / "large-evidence.log").write_text("runtime output")
        self.assertEqual(self.current_identity(), before)

    def test_binding_is_per_worktree_and_restores_the_frozen_helper(self):
        cache = Path(self.git("rev-parse", "--git-path", "dev-spec"))
        if not cache.is_absolute():
            cache = self.root / cache
        frozen = (self.run / "bootstrap/helper.py").read_bytes()
        (cache / "helper.py").write_text("stale cache")
        self.invoke("init", "--run-dir", str(self.run), expected=0)
        self.assertEqual((cache / "helper.py").read_bytes(), frozen)
        worktree = Path(self.temporary.name) / "other worktree"
        self.git("worktree", "add", "-qb", "other", str(worktree))
        result = subprocess.run([sys.executable, str(HELPER), "identity"], cwd=worktree,
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)

    def start_server(self, argv, **options):
        state = self.run / "live-app"
        command = [sys.executable, str(HELPER), "serve", "--state-dir", str(state),
                   "--cwd", str(self.root), "--ready-url", options.get("url", "http://127.0.0.1:1"),
                   "--ready-timeout", str(options.get("ready_timeout", 5)), "--lifetime", "15", "--", *argv]
        log = tempfile.TemporaryFile()
        self.addCleanup(log.close)
        supervisor = subprocess.Popen(command, stdout=log, stderr=log)

        def cleanup():
            if supervisor.poll() is None:
                supervisor.terminate()
                supervisor.wait(timeout=15)

        self.addCleanup(cleanup)
        return supervisor, state

    def await_file(self, path, supervisor):
        deadline = time.monotonic() + 8
        while not path.exists() and time.monotonic() < deadline:
            self.assertIsNone(supervisor.poll(), "supervisor exited before " + str(path))
            time.sleep(0.05)
        self.assertTrue(path.is_file(), str(path))

    def test_app_supervisor_captures_readiness_and_stops_only_owned_child(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        supervisor, state = self.start_server(
            [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
            url="http://127.0.0.1:" + str(port))
        self.await_file(state / "ready.json", supervisor)
        child_pid = json.loads((state / "process.json").read_text())["pid"]
        self.invoke("stop", "--state-dir", str(state), expected=0)
        self.assertEqual(supervisor.wait(timeout=5), 0)
        result = json.loads((state / "result.json").read_text())
        self.assertTrue(result["ready"])
        self.assertEqual(result["reason"], "stop_requested")
        self.assertLess(result["exit_code"], 0)
        with self.assertRaises(ProcessLookupError):
            os.kill(child_pid, 0)

    def test_app_early_exit_is_not_success(self):
        supervisor, state = self.start_server([sys.executable, "-c", "raise SystemExit(19)"])
        self.assertEqual(supervisor.wait(timeout=5), 19)
        self.assertEqual(json.loads((state / "result.json").read_text())["exit_code"], 19)

    def test_app_readiness_timeout_stops_the_child(self):
        supervisor, state = self.start_server([sys.executable, "-c", "import time; time.sleep(30)"], ready_timeout=0.1)
        self.assertNotEqual(supervisor.wait(timeout=5), 0)
        self.assertEqual(json.loads((state / "result.json").read_text())["reason"], "readiness_timeout")

    def test_spec_delta_is_content_bound_and_sync_is_idempotent(self):
        self.acceptance_contract()
        delta = self.run / "plan/delta.md"
        content = (
            "# Helper validation\n\n## ADDED\n\n"
            "### Requirement: helpers/HELPER-REQ-001 — Publish accepted results\n\n"
            "The engine publishes accepted results.\n\n"
            "#### Scenario: HELPER-SCN-001 — Publish after validation\n"
            "- GIVEN a completed helper turn\n"
            "- WHEN validation accepts the result\n"
            "- THEN the engine publishes the linked response\n\n"
            "## MODIFIED\n\n## REMOVED\n"
        )
        delta.write_text(content)
        self.project["spec"] = {"slug": "helper-validation", "non_live": {},
                                "delta_sha256": hashlib.sha256(delta.read_bytes()).hexdigest()}
        self.project["acceptance"]["criteria"][0].update(
            scenario="HELPER-SCN-001", requirement="HELPER-REQ-001"
        )
        self.save_contract()
        self.invoke("spec-plan", expected=0)
        plan = self.run / "plan/dev-plan.md"
        plan.write_text("# Approved plan\n")
        (plan.parent / "c4-manifest.json").write_text(json.dumps({
            "plan_sha256": hashlib.sha256(plan.read_bytes()).hexdigest(),
            "project_sha256": self.current_identity()["contract_sha256"],
        }))
        self.invoke("spec-approved", expected=0)
        plan.write_text("# Different plan\n")
        self.invoke("spec-approved", expected=1)
        plan.write_text("# Approved plan\n")
        delta.write_text(content + "\n")
        self.assertIn("differs from", self.invoke("spec-plan", expected=1).stdout)
        delta.write_text(content)

        self.accepted_live()
        self.invoke("spec-sync", expected=1)
        self.invoke("live-gate", expected=0)
        self.invoke("spec-sync", expected=0)
        spec = self.root / "specs/helpers/spec.md"
        self.assertIn("### Requirement: HELPER-REQ-001", spec.read_text())
        archive, = (self.root / "specs/archive").iterdir()
        self.assertEqual((archive / "delta.md").read_text(), content)
        handoff = json.loads((archive / "handoff.json").read_text())
        self.assertEqual(handoff["criteria"], [
            {"id": "L1", "scenario": "HELPER-SCN-001", "status": "PASS"}
        ])
        self.invoke("spec-sync", expected=0)
        self.invoke("spec-verify", expected=0)
        spec.write_text(spec.read_text().replace("linked response", "different response"))
        self.assertIn("differs from the approved baseline", self.invoke("spec-verify", expected=1).stdout)

    def test_modification_and_removal_preserve_other_requirements(self):
        from spec_contract import parse_delta, project_updates

        root = self.root.resolve()
        spec = root / "specs/helpers/spec.md"
        spec.parent.mkdir(parents=True)
        original = ("# Helpers\n\n## Requirements\n\n"
                    "### Requirement: HELP-REQ-001 — Return a result\n\nReturn a result.\n\n"
                    "### Requirement: HELP-REQ-002 — Legacy result\n\nReturn legacy data.\n\n"
                    "### Requirement: HELP-REQ-003 — Pause\n\nHonor pause.\n")
        spec.write_text(original)
        self.git("add", "specs")
        self.git("commit", "-qm", "Add helper baseline")
        head = self.git("rev-parse", "HEAD")
        changes, _ = parse_delta(
            "## ADDED\n\n## MODIFIED\n\n"
            "### Requirement: helpers/HELP-REQ-001 — Return an accepted result\n\n"
            "Return an accepted result.\n\n"
            "#### Scenario: HELP-SCN-001 — Accepted\n"
            "- GIVEN a result\n- WHEN accepted\n- THEN return the result\n\n"
            "## REMOVED\n\n### Requirement: helpers/HELP-REQ-002 — Legacy result\n\n"
            "Reason: The old format is retired.\n\n"
            "#### Scenario: HELP-SCN-002 — Legacy format is retired\n"
            "- GIVEN the caller requests legacy data\n- WHEN it runs\n- THEN reject the request\n"
        )
        _, updated = project_updates(root, head, changes)[spec]
        self.assertIn("Return an accepted result.", updated)
        self.assertNotIn("HELP-REQ-002", updated)
        self.assertIn("### Requirement: HELP-REQ-003 — Pause\n\nHonor pause.", updated)
        spec.write_text(original.replace("Return a result.", "Return structured data."))
        self.git("add", "specs")
        self.git("commit", "-qm", "Update base requirement")
        base_ref = self.git("rev-parse", "HEAD")
        spec.write_text(updated)
        with self.assertRaisesRegex(ValueError, "base branch changed"):
            project_updates(root, head, changes, base_ref=base_ref)

    def two_requirement_delta(self):
        self.acceptance_contract()
        delta = self.run / "plan/delta.md"
        content = "# Two helpers\n\n## ADDED\n\n"
        for n in ("1", "2"):
            content += (f"### Requirement: helpers/HELPER-REQ-00{n} — Behavior {n}\n\nBehavior {n}.\n\n"
                        f"#### Scenario: HELPER-SCN-00{n} — Scenario {n}\n"
                        "- GIVEN a helper\n- WHEN it runs\n- THEN it behaves\n\n")
        delta.write_text(content + "## MODIFIED\n\n## REMOVED\n")
        first = self.project["acceptance"]["criteria"][0]
        self.project["acceptance"]["criteria"] = [
            dict(first, id="L1", scenario="HELPER-SCN-001", requirement="HELPER-REQ-001"),
            dict(first, id="L2", scenario="HELPER-SCN-002", requirement="HELPER-REQ-002"),
            dict(first, id="L3", requirement="RETAINED-REQ-001"),
        ]
        self.project["spec"] = {"slug": "two-helpers", "non_live": {},
                                "delta_sha256": hashlib.sha256(delta.read_bytes()).hexdigest()}
        self.save_contract()

    def test_overridden_live_failure_defers_only_its_requirement(self):
        self.two_requirement_delta()
        self.invoke("spec-plan", expected=0)
        path, result = self.accepted_live()
        rows = [dict(result["criteria"][0], id=cid) for cid in ("L1", "L2", "L3")]
        rows[1]["status"] = "FAIL"
        stage = path.parent
        question = {"id": "q1", "options": ["Override: continue with this recorded failure"],
                    "question": f"tree {result['tree']} contract {result['contract_sha256']}"}
        (stage / "q1.question.json").write_text(json.dumps(question))
        (stage / "q1.answer.json").write_text(json.dumps(
            {"id": "q1", "from_options": True, "answer": question["options"][0]}))
        result.update(criteria=rows, verdict="FAIL", decision="override", answer_file="q1.answer.json")
        path.write_text(json.dumps(result))
        self.invoke("live-gate", expected=0)
        self.assertIn("DEFERRED", self.invoke("spec-sync", expected=0).stdout)
        spec = (self.root / "specs/helpers/spec.md").read_text()
        self.assertIn("HELPER-REQ-001", spec)
        self.assertNotIn("HELPER-REQ-002", spec)
        archive, = (self.root / "specs/archive").iterdir()
        handoff = json.loads((archive / "handoff.json").read_text())
        self.assertEqual(handoff["deferred_requirements"], ["HELPER-REQ-002"])
        self.assertEqual([c["id"] for c in handoff["criteria"]], ["L1", "L2"])
        self.invoke("spec-verify", expected=0)

    def test_requirement_ids_are_unique_across_domains(self):
        from spec_contract import parse_delta

        scenario = "#### Scenario: {0}-SCN-001 — S\n- GIVEN a\n- WHEN b\n- THEN c\n\n"
        with self.assertRaisesRegex(ValueError, "two domains"):
            parse_delta("## ADDED\n\n"
                        "### Requirement: one/SHARED-REQ-001 — A\n\n" + scenario.format("ONE") +
                        "### Requirement: two/SHARED-REQ-001 — B\n\n" + scenario.format("TWO") +
                        "## MODIFIED\n\n## REMOVED\n")

    def test_sync_keeps_untouched_requirements_byte_for_byte(self):
        from spec_contract import parse_delta, project_updates

        root = self.root.resolve()
        spec = root / "specs/helpers/spec.md"
        spec.parent.mkdir(parents=True)
        original = ("# Helpers\n\n## Requirements\n\n"
                    "### Requirement: HELP-REQ-001 — Return a result\n\nReturn a result.\n\n\n"
                    "### Requirement: HELP-REQ-002 — Pause\n\nHonor pause.\n")
        spec.write_text(original)
        self.git("add", "specs")
        self.git("commit", "-qm", "Add helper baseline")
        changes, _ = parse_delta(
            "## ADDED\n\n### Requirement: helpers/HELP-REQ-003 — Resume\n\nResume work.\n\n"
            "#### Scenario: HELP-SCN-003 — Resume\n- GIVEN a pause\n- WHEN resumed\n- THEN work continues\n\n"
            "## MODIFIED\n\n## REMOVED\n")
        _, updated = project_updates(root, self.git("rev-parse", "HEAD"), changes)[spec]
        self.assertEqual(updated, original + "\n### Requirement: HELP-REQ-003 — Resume\n\nResume work.\n\n"
                         "#### Scenario: HELP-SCN-003 — Resume\n- GIVEN a pause\n- WHEN resumed\n"
                         "- THEN work continues\n")

    def test_preflight_failure_never_produces_a_passing_receipt(self):
        self.project["checks"]["preflight"] = {
            "commands": [{"argv": [sys.executable, "-c", "raise SystemExit(7)"], "timeout": 5}]
        }
        self.save_contract()
        self.invoke("checks", "--group", "preflight", "--stage", "implement", expected=7)
        self.invoke("receipt", "--group", "preflight", "--stage", "implement", expected=1)

    def test_app_refuses_an_already_owned_readiness_port(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            supervisor, state = self.start_server([sys.executable, "-c", "raise SystemExit(0)"],
                                                  url="http://127.0.0.1:" + str(port))
            self.assertNotEqual(supervisor.wait(timeout=5), 0)
            self.assertEqual(json.loads((state / "result.json").read_text())["reason"], "port_in_use")
            self.assertFalse((state / "process.json").exists())

    def test_interrupt_of_supervisor_still_stops_child_and_persists_exit(self):
        supervisor, state = self.start_server([sys.executable, "-c", "import time; time.sleep(30)"])
        self.await_file(state / "process.json", supervisor)
        supervisor.send_signal(signal.SIGTERM)
        self.assertEqual(supervisor.wait(timeout=15), 130)
        self.assertLess(json.loads((state / "result.json").read_text())["exit_code"], 0)


class SplitTests(PipelineCase):
    def split(self, *parts):
        self.project["review"] = {"sections": [{"id": s} for s in ("S1", "S2", "S3")]}
        self.project["split"] = {"reason": "the API needs the storage", "parts": [
            {"id": i, "name": i.title(), "sections": sections, "task": "Do " + i} for i, sections in parts]}
        self.save_contract()

    def stages(self):
        self.invoke("split-plan", expected=0)
        self.invoke("split-plan", "--check", expected=0)
        return json.loads((self.run / "plan/stages.json").read_text())["stages"]

    def test_one_piece_is_the_implement_stage(self):
        self.split(("all", ["S1", "S2", "S3"]))
        stage, = self.stages()
        self.assertEqual((stage["id"], stage["template"]), ("implement", "implement"))
        self.assertIn("S1, S2, S3", stage["task"])

    def test_parts_run_in_order_and_implement_checks_them(self):
        self.split(("storage", ["S2"]), ("api", ["S1", "S3"]))
        self.assertEqual([(s["id"], s["template"], s.get("depends_on")) for s in self.stages()], [
            ("implement-storage", "implement", None),
            ("implement-api", "implement", ["implement-storage"]),
            ("implement", "integrate", ["implement-storage", "implement-api"])])

    def test_stages_follow_only_the_approved_split(self):
        self.split(("storage", ["S1"]), ("api", ["S2", "S3"]))
        self.stages()
        self.split(("all", ["S1", "S2", "S3"]))
        self.assertIn("differs from the approved split", self.invoke("split-plan", "--check", expected=1).stdout)
        del self.project["split"]
        self.save_contract()
        self.invoke("split-plan", expected=1)

    def test_every_section_is_in_exactly_one_part(self):
        for parts in ([("a", ["S1", "S2"])], [("a", ["S1", "S2"]), ("b", ["S2", "S3"])],
                      [("a", ["S1", "S2", "S3"]), ("b", [])], [("a", ["S1"]), ("a", ["S2", "S3"])], [("../a", ["S1", "S2", "S3"])]):
            self.split(*parts)
            self.invoke("split-plan", expected=1)

    def test_a_part_keeps_its_own_receipt(self):
        self.split(("storage", ["S1"]), ("api", ["S2", "S3"]))
        self.command("print('ok')")
        self.invoke("checks", "--group", "implement", "--stage", "implement-storage", expected=0)
        self.invoke("receipt", "--group", "implement", "--stage", "implement-storage", expected=0)
        self.invoke("receipt", "--group", "implement", "--stage", "implement", expected=1)
        self.invoke("checks", "--group", "implement", "--stage", "implement", "--reuse",
                    str(self.run / "implement-storage/checks-implement.json"), expected=0)
        self.invoke("checks", "--group", "implement", "--stage", "../elsewhere", expected=2)


if __name__ == "__main__":
    unittest.main()
