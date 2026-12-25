#!/usr/bin/env python3
"""Project-independent command evidence and app supervision for dev-spec."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time
import tempfile
import urllib.error
import urllib.parse
import urllib.request


sys.dont_write_bytecode = True
import spec_contract


OVERRIDE = "Override: continue with this recorded failure"
MAX_PARTS = 8


def read_json(path):
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    temporary.replace(path)


def git(root, *argv):
    return subprocess.check_output(["git", "-C", str(root), *argv], stderr=subprocess.PIPE)


def root_dir():
    return Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip()).resolve()


def cache_dir(root):
    path = Path(git(root, "rev-parse", "--git-path", "dev-spec").decode().strip())
    return path if path.is_absolute() else root / path


def binding():
    root = root_dir()
    data = read_json(cache_dir(root) / "binding.json")
    if Path(data["root"]) != root:
        raise ValueError("pipeline binding belongs to another worktree")
    return root, Path(data["run_dir"])


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprint(root, extra_paths=(), exclude_paths=(), scope=None):
    names = set(git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0"))
    names.discard(b"")
    if scope is not None:
        validate_paths(scope)
        names = {name for name in names if any(
            os.fsdecode(name) == item or item == "." or os.fsdecode(name).startswith(item.rstrip("/") + "/")
            for item in scope)}
        names.update(os.fsencode(item) for item in scope if not (root / item).exists())
    for name in extra_paths:
        path = (root / name).resolve()
        path.relative_to(root)
        if not path.exists():
            raise ValueError("missing declared input: " + str(path))
        paths = path.rglob("*") if path.is_dir() else [path]
        names.update(os.fsencode(p.relative_to(root)) for p in paths if not p.is_dir())
    result = hashlib.sha256()
    for name in sorted(names):
        path = root / os.fsdecode(name)
        if any(path == excluded or excluded in path.parents for excluded in exclude_paths):
            continue
        result.update(name + b"\0")
        try:
            mode = path.lstat().st_mode
            result.update(str(stat.S_IFMT(mode) | (mode & 0o111)).encode() + b"\0")
            if path.is_symlink():
                result.update(os.fsencode(os.readlink(path)))
            elif path.is_file():
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        result.update(block)
            elif path.is_dir():
                result.update(fingerprint(path).encode())
        except FileNotFoundError:
            result.update(b"deleted")
        result.update(b"\0")
    return result.hexdigest()


def contract(run):
    path = run / "plan" / "project.json"
    data = read_json(path)
    if data.get("schema_version") not in (1, 2):
        raise ValueError("project.json needs schema_version: 1 or 2")
    if not data.get("environment_id") or not data.get("base_branch"):
        raise ValueError("project.json needs environment_id and base_branch")
    groups = ["implement", "docs", "final"]
    if "preflight" in data["checks"]:
        groups.append("preflight")
    for group in groups:
        item = data["checks"][group]
        source = item.get("source", "local")
        if source == "github-actions" and group == "final":
            if set(item) - {"source", "repository", "workflow", "branch", "required_jobs", "prepare"}:
                raise ValueError("CI final accepts one source and optional prepare commands")
            for field, pattern in (("repository", r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+"),
                                   ("workflow", r"[A-Za-z0-9_.-]+\.ya?ml")):
                if not isinstance(item.get(field), str) or not re.fullmatch(pattern, item[field]):
                    raise ValueError("invalid CI " + field)
            branch = item.get("branch", "")
            if (not isinstance(branch, str) or not branch or branch == data["base_branch"] or branch.startswith("-")
                    or subprocess.run(["git", "check-ref-format", "refs/heads/" + branch]).returncode):
                raise ValueError("CI requires a valid candidate branch distinct from base")
            jobs = item.get("required_jobs")
            if (not isinstance(jobs, list) or not jobs or any(
                    not isinstance(j, str) or not j.strip() for j in jobs) or len(jobs) != len(set(jobs))):
                raise ValueError("CI requires unique, nonempty job names")
            for command in item.get("prepare", []):
                validate_command(command)
            continue
        if source != "local" or any(k in item for k in ("repository", "workflow", "branch", "required_jobs")):
            raise ValueError("only final may select GitHub Actions")
        if not isinstance(item.get("commands"), list):
            raise ValueError(group + " needs a commands array")
        if not item["commands"] and not item.get("skip_reason"):
            raise ValueError(group + " needs commands or a justified skip_reason")
        if group == "preflight" and (item.get("prepare") or item.get("input_paths")):
            raise ValueError("preflight is read-only and its receipt covers the whole candidate")
        for command in item["commands"]:
            validate_command(command)
            if "input_paths" in command:
                validate_paths(command["input_paths"])
                if group == "final":
                    raise ValueError("final commands must cover the complete source tree")
                if "input_paths" in item and any(not any(
                        parent == "." or child == parent or child.startswith(parent + "/")
                        for parent in item["input_paths"]) for child in command["input_paths"]):
                    raise ValueError("command input_paths must be covered by group input_paths")
        for command in item.get("prepare", []):
            validate_command(command)
        if "input_paths" in item:
            validate_paths(item["input_paths"])
            if group == "final":
                raise ValueError("final checks must cover the complete source tree")
    if not isinstance(data.get("live", {}).get("required"), bool) or not data["live"].get("reason"):
        raise ValueError("project.json needs live.required and live.reason")
    if "input_paths" in data["live"]:
        validate_paths(data["live"]["input_paths"])
    if data["schema_version"] == 2:
        validate_acceptance(data)
        spec_contract.load(run / "plan", data)
    if "split" in data:
        validate_split(data)
    return data, digest(path)


def validate_split(data):
    split = data["split"]
    parts = split.get("parts") if isinstance(split, dict) else None
    if (not isinstance(parts, list) or not 1 <= len(parts) <= MAX_PARTS or set(split) != {"reason", "parts"}
            or not isinstance(split["reason"], str) or not split["reason"].strip()):
        raise ValueError(f"split needs a reason and 1 to {MAX_PARTS} parts")
    for part in parts:
        if (not isinstance(part, dict) or set(part) != {"id", "name", "sections", "task"}
                or any(not isinstance(part[k], str) or not part[k].strip() for k in ("id", "name", "task"))
                or not re.fullmatch(spec_contract.SLUG, part["id"]) or not isinstance(part["sections"], list)):
            raise ValueError("a split part needs only id (lowercase words and dashes), name, sections and task")
    if len({part["id"] for part in parts}) != len(parts):
        raise ValueError("split part IDs must be unique")
    planned = sorted(section["id"] for section in data["review"]["sections"])
    if sorted(section for part in parts for section in part["sections"]) != planned or not all(p["sections"] for p in parts):
        raise ValueError("every section of review.sections belongs to exactly one split part")


def stage_plan(data):
    """The last stage is always `implement`: later stages read the final evidence from its directory."""
    parts = data["split"]["parts"]

    def task(part):
        return f"Plan sections: {', '.join(part['sections'])}.\n\n{part['task'].strip()}"

    if len(parts) == 1:
        return [{"id": "implement", "template": "implement", "name": parts[0]["name"],
                 "task": "The whole approved plan, one piece. " + task(parts[0])}]
    stages = []
    for number, part in enumerate(parts, 1):
        stage = {"id": "implement-" + part["id"], "template": "implement", "name": part["name"],
                 "task": f"Part {number} of {len(parts)} of the approved split. " + task(part)}
        if stages:
            stage["depends_on"] = [stages[-1]["id"]]
        stages.append(stage)
    names = [stage["id"] for stage in stages]
    return stages + [{"id": "implement", "template": "integrate", "name": "Check the parts together",
                      "task": "Check these parts together: " + ", ".join(names) + ".", "depends_on": names}]


def split_plan(args):
    _, run = binding()
    data, _ = contract(run)
    if "split" not in data:
        raise ValueError("project.json needs the approved split")
    path = run / "plan" / "stages.json"
    expected = {"version": 1, "stages": stage_plan(data)}
    if not args.check:
        write_json(path, expected)
    elif read_json(path) != expected:
        raise ValueError("stages.json differs from the approved split; run split-plan")
    print("PASS: stages to add: " + ", ".join(stage["id"] for stage in expected["stages"]))
    return 0


def validate_paths(paths):
    if (not isinstance(paths, list) or not paths or any(
            not isinstance(p, str) or not p or Path(p).is_absolute() or ".." in Path(p).parts
            or p != Path(p).as_posix() for p in paths)):
        raise ValueError("input_paths must be nonempty project-relative paths without parent traversal")


def validate_acceptance(data):
    acceptance = data["acceptance"]
    interfaces = acceptance["interfaces"]
    allowed = {"api", "cli", "ui", "library", "docs"}
    if (not isinstance(interfaces, list) or not interfaces or len(set(interfaces)) != len(interfaces)
            or any(i not in allowed for i in interfaces) or not acceptance.get("reason")):
        raise ValueError("acceptance needs justified interfaces")
    ui = acceptance["ui"]
    if ui.get("mode") not in ("none", "behavior", "visual", "prototype") or not ui.get("reason"):
        raise ValueError("acceptance.ui needs mode and reason")
    if ("ui" in interfaces) != (ui["mode"] != "none"):
        raise ValueError("UI interface and UI mode disagree")
    if ui["mode"] != "none":
        surfaces = ui.get("surfaces")
        if (not isinstance(surfaces, list) or not surfaces or any(
                not isinstance(s, str) or not s.strip() for s in surfaces) or len(set(surfaces)) != len(surfaces)):
            raise ValueError("UI acceptance needs unique affected surfaces/states")
        if not data["live"]["required"]:
            raise ValueError("affected UI behavior requires live acceptance")
    if ui["mode"] == "prototype" and not ui.get("references"):
        raise ValueError("prototype mode needs approved reference paths")
    criteria = acceptance["criteria"]
    if not isinstance(criteria, list) or (data["live"]["required"] and not criteria):
        raise ValueError("required live acceptance needs atomic criteria")
    ids = set()
    for criterion in criteria:
        cid = criterion.get("id")
        if not isinstance(cid, str) or not cid.strip() or cid in ids:
            raise ValueError("acceptance criterion IDs must be unique and nonempty")
        ids.add(cid)
        if (criterion.get("interface") not in interfaces or any(
                not isinstance(criterion.get(k), str) or not criterion[k].strip()
                for k in ("requirement", "action", "expected"))):
            raise ValueError("criterion needs requirement, interface, action and expected observation")
        if criterion.get("evidence_kind") not in ("observation", "network", "screenshot", "measurement"):
            raise ValueError("criterion needs an evidence_kind")
        if "input_paths" in criterion:
            validate_paths(criterion["input_paths"])
    if not data["live"]["required"] and criteria:
        raise ValueError("non-executable acceptance cannot leave live criteria unexecuted")
    if ui["mode"] != "none" and not any(c["interface"] == "ui" for c in criteria):
        raise ValueError("UI acceptance needs UI criteria")


def identity(root, run, data, contract_hash, scope=None):
    return {"tree": fingerprint(root, data.get("input_paths", []), (run,), scope),
            "contract_sha256": contract_hash, "environment_id": data["environment_id"]}


class IdentitySnapshot:
    """Share content identities inside one read-only operation, then check stability."""

    def __init__(self, root, run, data, contract_hash):
        self.args = root, run, data, contract_hash
        self.values = {}

    def get(self, scope=None):
        key = None if scope is None else tuple(sorted(set(scope)))
        if key not in self.values:
            self.values[key] = identity(*self.args, scope)
        return self.values[key]

    def verify(self):
        for scope, before in self.values.items():
            if identity(*self.args, None if scope is None else list(scope)) != before:
                raise ValueError("inputs changed during evidence validation; retry on a stable tree")


def print_identity(args):
    root, run = binding()
    data, contract_hash = contract(run)
    if getattr(args, "criteria", False):
        snapshot = IdentitySnapshot(root, run, data, contract_hash)
        values = {c["id"]: snapshot.get(c.get("input_paths", data["live"].get("input_paths")))
                  for c in data["acceptance"]["criteria"]}
        snapshot.verify()
        print(json.dumps(values))
        return 0
    scope = data["live"].get("input_paths") if args.live or args.criterion else None
    if args.criterion:
        matches = [c for c in data["acceptance"]["criteria"] if c["id"] == args.criterion]
        if not matches:
            raise ValueError("unknown acceptance criterion")
        scope = matches[0].get("input_paths", scope)
    value = identity(root, run, data, contract_hash, scope)
    print(value["tree"] if args.action == "fingerprint" else json.dumps(value))
    return 0


def validate_command(command):
    argv = command.get("argv")
    if not isinstance(argv, list) or not argv or any(not isinstance(x, str) for x in argv):
        raise ValueError("commands need a nonempty argv array of strings")
    timeout = command.get("timeout", 900)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("command timeout must be positive seconds")


def stop_child(child):
    if child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def execute(command, root, output):
    validate_command(command)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    cwd = (root / command.get("cwd", ".")).resolve()
    cwd.relative_to(root)
    started = time.time()
    child = None
    code = 127
    with output.open("wb") as log:
        try:
            child = subprocess.Popen(command["argv"], cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
            try:
                code = child.wait(timeout=command.get("timeout", 900))
            except subprocess.TimeoutExpired:
                code = 124
            except KeyboardInterrupt:
                code = 130
            finally:
                stop_child(child)
        except OSError as error:
            log.write((str(error) + "\n").encode())
    result = {"argv": command["argv"], "cwd": str(cwd), "exit_code": code,
              "seconds": round(time.time() - started, 3), "log": str(output),
              "process_exit_code": child.returncode if child is not None else None}
    write_json(output.with_suffix(".json"), result)
    print(json.dumps({"exit_code": code, "log": str(output)}, ensure_ascii=False))
    if code:
        print(output.read_text(errors="replace")[-4000:])
    return code


def initialize(args):
    root, run = root_dir(), Path(args.run_dir).resolve()
    directory = run / "bootstrap"
    directory.mkdir(parents=True, exist_ok=True)
    frozen = directory / "helper.py"
    if not frozen.exists():
        spec_frozen = directory / "spec_contract.py"
        shutil.copyfile(Path(__file__).with_name("spec_contract.py"), spec_frozen)
        shutil.copyfile(Path(__file__).resolve(), frozen)
        metadata = {"schema_version": 1, "root": str(root), "run_dir": str(run),
                    "head": git(root, "rev-parse", "HEAD").decode().strip(),
                    "tree": fingerprint(root, exclude_paths=(run,)), "helper_sha256": digest(frozen),
                    "spec_contract_sha256": digest(spec_frozen), "created_at": time.time()}
        if args.flow:
            shutil.copyfile(args.flow, directory / "flow.yaml")
            metadata["flow_sha256"] = digest(directory / "flow.yaml")
        try:
            metadata["afm_version"] = subprocess.check_output(["afm", "--version"], timeout=5).decode().strip()
        except (OSError, subprocess.SubprocessError):
            metadata["afm_version"] = "unavailable"
        write_json(directory / "metadata.json", metadata)
    cache = cache_dir(root)
    cache.mkdir(parents=True, exist_ok=True)
    if frozen.resolve() != (cache / "helper.py").resolve():
        shutil.copyfile(directory / "spec_contract.py", cache / "spec_contract.py")
        shutil.copyfile(frozen, cache / "helper.py")
    write_json(cache / "binding.json", {"root": str(root), "run_dir": str(run)})
    print(json.dumps({"run_dir": str(run), "helper": str(cache / "helper.py")}))
    return 0


def github_pages(endpoint, field):
    output = subprocess.check_output(["gh", "api", "--hostname", "github.com", "--paginate",
                                      "--slurp", endpoint], timeout=60)
    return [row for page in json.loads(output) for row in page[field]]


def ci_evidence(group, sha):
    repo, workflow, branch = (group[k] for k in ("repository", "workflow", "branch"))
    api = f"repos/{repo}/actions"
    query = urllib.parse.urlencode(dict(head_sha=sha, event="push", branch=branch, per_page=100))
    runs = github_pages(f"{api}/workflows/{workflow}/runs?{query}", "workflow_runs")
    if not runs:
        return None
    latest = max(runs, key=lambda r: (r["run_number"], r["run_attempt"]))
    if (latest["head_sha"] != sha or latest["head_branch"] != branch or latest["event"] != "push"
            or latest["path"] != ".github/workflows/" + workflow
            or any(latest[k]["full_name"].lower() != repo.lower() for k in ("repository", "head_repository"))):
        raise ValueError("CI returned a different candidate or workflow")
    if latest["status"] != "completed":
        return None
    run_id, attempt = latest["id"], latest["run_attempt"]
    result = dict(repository=repo, workflow=workflow, branch=branch, sha=sha,
                  run_id=run_id, attempt=attempt, url=latest["html_url"],
                  conclusion=latest["conclusion"], jobs=[], passed=False)
    jobs = github_pages(f"{api}/runs/{run_id}/attempts/{attempt}/jobs?per_page=100", "jobs")
    for job in jobs:
        if job["name"] in group["required_jobs"]:
            if job["run_id"] != run_id or job["head_sha"] != sha or job.get("run_attempt", attempt) != attempt:
                raise ValueError("CI job belongs to another candidate or attempt")
            result["jobs"].append({k: job[k] for k in ("id", "name", "status", "conclusion", "html_url")})
    result["jobs"].sort(key=lambda j: j["id"])
    result["passed"] = (latest["conclusion"] == "success"
                        and sorted(j["name"] for j in result["jobs"]) == sorted(group["required_jobs"])
                        and all(j["status"] == "completed" and j["conclusion"] == "success" for j in result["jobs"]))
    return result


def clean_head(root, run):
    for entry in git(root, "status", "--porcelain=v1", "-z", "-uall", "--ignore-submodules=none").split(b"\0"):
        if entry and not (entry.startswith(b"?? ") and run in (root / os.fsdecode(entry[3:])).parents):
            raise ValueError("CI needs a clean committed candidate")
    return git(root, "rev-parse", "HEAD").decode().strip()


def ci_check(args, root, run, data, group, key, verify=False):
    if args.stage != "merge":
        raise ValueError("CI evidence is collected after the candidate is committed in merge")
    sha = clean_head(root, run)
    receipt = run / args.stage / "checks-final-ci.json"
    if verify:
        saved = read_json(receipt)
        if saved.get("sha") != sha or any(saved.get(k) != v for k, v in key.items()):
            raise ValueError("stale CI receipt")
    else:
        archive_receipt(receipt)
        write_json(receipt, dict(key, sha=sha, passed=False))
    deadline = time.monotonic() + getattr(args, "wait", 0)
    while True:
        result = ci_evidence(group, sha)
        if result is not None:
            break
        if verify or time.monotonic() >= deadline:
            raise ValueError("CI run is missing or still pending for " + sha)
        time.sleep(min(15, max(0, deadline - time.monotonic())))
    if clean_head(root, run) != sha or identity(root, run, data, digest(run / "plan/project.json")) != key:
        raise ValueError("candidate or contract changed during CI validation")
    evidence = dict(key, **result)
    if verify:
        if evidence != saved:
            raise ValueError("CI attempt changed; collect a new receipt")
    else:
        write_json(receipt, evidence)
    if not result["passed"]:
        raise ValueError("CI final failed or required jobs are missing: " + result["url"])
    print("PASS: " + result["url"])
    return 0


def final_source(args):
    _, run = binding()
    data, _ = contract(run)
    print(data["checks"]["final"].get("source", "local"))


def checks(args):
    root, run = binding()
    data, contract_hash = contract(run)
    group = check_group(data, args.group)
    key = identity(root, run, data, contract_hash, group.get("input_paths"))
    before = key["tree"]
    receipt = run / args.stage / ("checks-" + args.group + ".json")
    if group.get("source") == "github-actions":
        if group.get("prepare") and not valid_receipt(
                read_json(run / args.stage / "prepare-final.json"), key, "final", group["prepare"]):
            raise ValueError("CI requires current preparation")
        return ci_check(args, root, run, data, group, key)
    if args.reuse and not args.fresh:
        previous = read_json(args.reuse)
        if valid_receipt(previous, key, args.group, group["commands"]):
            archive_receipt(receipt)
            write_json(receipt, dict(previous, reused_from=str(Path(args.reuse).resolve())))
            print("PASS: reused checks for this tree, contract and declared environment")
            return 0
    if group.get("prepare"):
        prepared = read_json(run / args.stage / ("prepare-" + args.group + ".json"))
        if not valid_receipt(prepared, key, args.group, group["prepare"]):
            raise ValueError("run prepare, inspect generated changes and freeze the candidate before checks")
    archive_receipt(receipt)
    result = dict(key, group=args.group, passed=False, commands=[], skip_reason=group.get("skip_reason", ""))
    write_json(receipt, result)
    for index, command in enumerate(group["commands"], 1):
        scope = command.get("input_paths", group.get("input_paths"))
        command_key = identity(root, run, data, contract_hash, scope)
        cache = run / args.stage / "checks" / "cache" / args.group
        cache_id = hashlib.sha256(json.dumps([command, command_key], sort_keys=True).encode()).hexdigest()
        cached = cache / (cache_id + ".json")
        if args.group != "final" and not args.fresh and cached.is_file():
            prior = read_json(cached)
            actual = prior.get("result", {})
            if (prior.get("identity") == command_key and prior.get("command") == command
                    and prior.get("root") == str(root) and actual.get("exit_code") == 0
                    and Path(actual.get("log", "")).is_file()):
                result["commands"].append(dict(actual, reused_from=str(cached)))
                print("REUSE: " + " ".join(command["argv"]), flush=True)
                continue
        if cached.is_file():
            cached.unlink()
        output = receipt.parent / "checks" / args.group / str(time.time_ns()) / (str(index) + ".log")
        code = execute(command, root, output)
        actual = read_json(output.with_suffix(".json"))
        result["commands"].append(actual)
        if code:
            write_json(receipt, result)
            return code
        if args.group != "final" and identity(root, run, data, contract_hash, scope) == command_key:
            write_json(cached, {"identity": command_key, "command": command,
                                "root": str(root), "result": actual})
    after = fingerprint(root, data.get("input_paths", []), (run,), group.get("input_paths"))
    result["tree_after"] = after
    result["passed"] = before == after
    write_json(receipt, result)
    if before != after:
        print("Checks changed the tree; inspect the changes and rerun on a stable tree", file=sys.stderr)
        return 1
    print("PASS: " + str(receipt))
    return 0


def archive_receipt(receipt):
    if receipt.exists():
        archived = receipt.parent / "checks" / "history" / (str(time.time_ns()) + "-" + receipt.name)
        archived.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(receipt, archived)


def prepare(args):
    root, run = binding()
    data, contract_hash = contract(run)
    group = data["checks"][args.group]
    key = identity(root, run, data, contract_hash, group.get("input_paths"))
    receipt = run / args.stage / ("prepare-" + args.group + ".json")
    archive_receipt(receipt)
    result = dict(key, group=args.group, passed=False, commands=[], tree_before=key["tree"])
    write_json(receipt, result)
    for index, command in enumerate(group.get("prepare", []), 1):
        output = receipt.parent / "checks" / ("prepare-" + args.group) / str(time.time_ns()) / (str(index) + ".log")
        code = execute(command, root, output)
        result["commands"].append(read_json(output.with_suffix(".json")))
        if code:
            write_json(receipt, result)
            return code
    result.update(identity(root, run, data, contract_hash, group.get("input_paths")), passed=True)
    write_json(receipt, result)
    print("Prepared candidate; inspect generated changes before review/checks: " + str(receipt))
    return 0


def valid_receipt(result, key, group, expected):
    recorded = result.get("commands", [])
    if (not result.get("passed") or result.get("group") != group
            or any(result.get(k) != v for k, v in key.items()) or len(recorded) != len(expected)):
        return False
    for wanted, actual in zip(expected, recorded):
        cwd = str((root_dir() / wanted.get("cwd", ".")).resolve())
        if (wanted["argv"] != actual["argv"] or actual.get("cwd") != cwd
                or actual["exit_code"] != 0 or not Path(actual["log"]).is_file()):
            return False
    return True


def check_group(data, group):
    if group == "preflight":
        return data["checks"].get(group, {"commands": [], "skip_reason": "No quick commands declared"})
    return data["checks"][group]


def check_receipt(args):
    root, run = binding()
    data, contract_hash = contract(run)
    group = check_group(data, args.group)
    if group.get("source") == "github-actions":
        key = identity(root, run, data, contract_hash)
        return ci_check(args, root, run, data, group, key, verify=True)
    result = read_json(run / args.stage / ("checks-" + args.group + ".json"))
    if not valid_receipt(result, identity(root, run, data, contract_hash, group.get("input_paths")), args.group, group["commands"]):
        raise ValueError("missing, failed or stale check receipt")
    print("PASS: current check receipt")
    return 0


def live_gate(args):
    root, run = binding()
    data, contract_hash = contract(run)
    snapshot = IdentitySnapshot(root, run, data, contract_hash)
    result_path = run / "live-run" / "result.json"
    result_hash = digest(result_path)
    code = validate_live(root, run, data, contract_hash, snapshot)
    snapshot.verify()
    if digest(result_path) != result_hash:
        raise ValueError("live result changed during evidence validation")
    if code == 0:
        write_json(result_path.with_name("spec-acceptance.json"),
                   {"result_sha256": result_hash, "contract_sha256": contract_hash})
    return code


def validate_live(root, run, data, contract_hash, snapshot):
    stage = run / "live-run"
    result = read_json(stage / "result.json")
    if result.get("tree") != snapshot.get(data["live"].get("input_paths"))["tree"]:
        raise ValueError("live-run evidence belongs to another tree")
    if result.get("contract_sha256") != contract_hash:
        raise ValueError("live-run evidence belongs to another project contract")
    verdict, decision = result.get("verdict"), result.get("decision")
    if not result.get("reason"):
        raise ValueError("live-run result needs a reason")
    if verdict == "NOT_APPLICABLE" and not data["live"]["required"] and decision == "continue":
        if data["schema_version"] == 2:
            acceptance_gate(root, run, data, contract_hash, result, snapshot)
        return 0
    evidence = result.get("evidence", [])
    if not evidence_files(stage, evidence):
        raise ValueError("live-run needs existing evidence files")
    waived = False
    if data["schema_version"] == 2:
        waived = acceptance_gate(root, run, data, contract_hash, result, snapshot)
    if verdict == ("ACCEPTED_WITH_EXCEPTIONS" if waived else "PASS") and decision == "continue":
        return 0
    if verdict == "FAIL" and decision == "override":
        answer_path = (stage / result["answer_file"]).resolve()
        if answer_path.parent != stage.resolve() or not answer_path.name.endswith(".answer.json"):
            raise ValueError("override answer must belong to this live-run stage")
        answer = read_json(answer_path)
        question = read_json(answer_path.with_name(answer_path.name.replace(".answer.json", ".question.json")))
        if (answer.get("id") and answer.get("id") == question.get("id") and answer.get("from_options") is True
                and answer.get("answer") == OVERRIDE and OVERRIDE in question.get("options", [])
                and result["tree"] in question.get("question", "")
                and contract_hash in question.get("question", "")):
            return 0
    raise ValueError("live-run is not accepted: retry/abort/failure cannot release dependants")


def evidence_files(stage, paths):
    return isinstance(paths, list) and bool(paths) and all(
        isinstance(p, str) and bool(p) and (stage / p).is_file() for p in paths)


def acceptance_gate(root, run, data, contract_hash, result, snapshot):
    stage = run / "live-run"
    if result.get("environment_id") != data["environment_id"]:
        raise ValueError("live evidence belongs to another environment")
    if result.get("pending_work") != [] or not isinstance(result.get("repairs"), list):
        raise ValueError("live acceptance needs reconciled pending_work and repairs")
    for repair in result["repairs"]:
        if (not repair.get("id") or not repair.get("invariant") or repair.get("status") != "accepted"
                or not evidence_files(stage, repair.get("review_evidence"))
                or not evidence_files(stage, repair.get("regression_evidence"))):
            raise ValueError("unfinished or unreviewed repair")
    rows = result.get("criteria", [])
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("live criteria must be records")
    expected_ids = {c["id"] for c in data["acceptance"]["criteria"]}
    if len(rows) != len(expected_ids) or {r.get("id") for r in rows} != expected_ids:
        raise ValueError("live result must cover every declared criterion exactly once")
    waived = False
    for criterion in data["acceptance"]["criteria"]:
        row = next(r for r in rows if r["id"] == criterion["id"])
        scope = criterion.get("input_paths", data["live"].get("input_paths"))
        key = snapshot.get(scope)
        if any(row.get(k) != v for k, v in key.items()):
            raise ValueError("stale criterion evidence: " + criterion["id"])
        if not row.get("observed") or not evidence_files(stage, row.get("evidence")):
            raise ValueError("criterion needs actual observation and existing evidence: " + criterion["id"])
        if row.get("status") == "WAIVED":
            if not row.get("reason") or not evidence_files(stage, [row.get("authorization_file")]):
                raise ValueError("waiver needs scoped user authorization")
            waived = True
        elif row.get("status") == "FAIL":
            if result.get("verdict") != "FAIL":
                raise ValueError("failed criterion cannot be reported as accepted")
        elif row.get("status") != "PASS":
            raise ValueError("unexecuted criterion cannot release live acceptance")
        if row.get("evidence_kind") != criterion["evidence_kind"]:
            raise ValueError("criterion evidence kind does not match the approved requirement")
    return waived


def ui_gate(args):
    root, run = binding()
    data, contract_hash = contract(run)
    if data["schema_version"] == 1 or data["acceptance"]["ui"]["mode"] == "none":
        return 0
    ui = data["acceptance"]["ui"]
    stage = run / "implement"
    preview = read_json(stage / "ui-preview.json")
    key = identity(root, run, data, contract_hash, data["live"].get("input_paths"))
    if any(preview.get(k) != v for k, v in key.items()):
        raise ValueError("UI preview belongs to another candidate")
    rows = preview.get("surfaces", [])
    if len(rows) != len(ui["surfaces"]) or {r.get("surface") for r in rows} != set(ui["surfaces"]):
        raise ValueError("UI preview must cover the selected surfaces/states exactly once")
    for row in rows:
        if not row.get("observed") or not evidence_files(stage, row.get("evidence")):
            raise ValueError("UI preview needs actual observations and evidence")
        if ui["mode"] == "prototype" and not evidence_files(stage, row.get("reference_evidence")):
            raise ValueError("prototype preview needs the matching reference evidence")
    return 0


def serve(args):
    directory = Path(args.state_dir).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
    validate_command({"argv": argv})
    env = os.environ.copy()
    for name in args.unset_env:
        env.pop(name, None)
    child = None
    reason, code, ready = "error", 127, False
    started = time.monotonic()
    with (directory / "app.log").open("wb") as log:
        try:
            url = urllib.parse.urlsplit(args.ready_url)
            if url.scheme not in ("http", "https") or not url.hostname:
                raise ValueError("readiness URL must be HTTP(S)")
            try:
                connection = socket.create_connection((url.hostname, url.port or (443 if url.scheme == "https" else 80)), timeout=1)
            except OSError:
                pass
            else:
                connection.close()
                reason = "port_in_use"
                raise ValueError("readiness port is already accepting connections; refusing to test another app")
            child = subprocess.Popen(argv, cwd=Path(args.cwd).resolve(), env=env, stdout=log, stderr=subprocess.STDOUT)
            write_json(directory / "process.json", {"pid": child.pid, "argv": argv})
            while True:
                if (directory / "stop").exists():
                    reason = "stop_requested"
                    break
                if child.poll() is not None:
                    reason = "exited"
                    break
                if time.monotonic() - started > args.lifetime:
                    reason = "lifetime_exceeded"
                    break
                if not ready:
                    try:
                        with urllib.request.urlopen(args.ready_url, timeout=1) as response:
                            ready = 200 <= response.status < 400
                    except (OSError, urllib.error.URLError):
                        pass
                    if ready:
                        write_json(directory / "ready.json", {"pid": child.pid, "url": args.ready_url})
                    elif time.monotonic() - started > args.ready_timeout:
                        reason = "readiness_timeout"
                        break
                time.sleep(0.2)
        except KeyboardInterrupt:
            reason = "interrupted"
            raise
        finally:
            if child is not None:
                stop_child(child)
                code = child.returncode
            write_json(directory / "result.json", {"reason": reason, "exit_code": code, "ready": ready})
    return 0 if reason == "stop_requested" and ready else (code if code and code > 0 else 1)


def request_stop(args):
    directory = Path(args.state_dir).resolve()
    if not (directory / "process.json").is_file():
        raise ValueError("no managed app in " + str(directory))
    (directory / "stop").touch()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if (directory / "result.json").is_file():
            print(json.dumps(read_json(directory / "result.json")))
            return 0
        time.sleep(0.1)
    raise ValueError("supervisor did not confirm shutdown; inspect its log")


def spec_gate(args):
    root, run = binding()
    data, contract_hash = contract(run)
    if data["schema_version"] != 2:
        raise ValueError("dev-spec requires project schema version 2")
    plan = run / "plan"
    if args.action == "spec-approved":
        manifest = read_json(plan / "c4-manifest.json")
        if manifest.get("project_sha256") != contract_hash or manifest.get("plan_sha256") != digest(plan / "dev-plan.md"):
            raise ValueError("plan or spec contract changed after approval")
        print("PASS: plan and spec contract match the approved revision")
        return 0
    delta = spec_contract.load(plan, data)
    if delta is None:
        print("No spec delta: " + data["spec"]["skip_reason"])
        return 0
    raw, changes, scenarios = delta
    metadata = read_json(run / "bootstrap" / "metadata.json")
    if args.action == "spec-plan":
        spec_contract.project_updates(root, metadata["head"], changes, pending=True)
        print("PASS: delta matches the baseline and all scenarios have planned evidence")
        return 0

    live, criteria = accepted_live_result(run, data, contract_hash)
    # Requirements whose live criteria failed or were waived stay unpublished.
    deferred = spec_contract.deferred_requirements(data, scenarios, criteria)
    base_ref = f"refs/heads/{data['base_branch']}" if getattr(args, "against_base", False) else None
    updates = spec_contract.project_updates(root, metadata["head"], changes, base_ref=base_ref, deferred=deferred)
    archive = spec_contract.archive_path(root, metadata, data["spec"]["slug"])
    handoff = {"schema_version": 2, "baseline_head": metadata["head"],
               "delta_sha256": data["spec"]["delta_sha256"], "acceptance": live["verdict"],
               "decision": live["decision"],
               "criteria": [{"id": c["id"], "scenario": c["scenario"], "status": criteria[c["id"]]}
                            for c in data["acceptance"]["criteria"] if "scenario" in c],
               "non_live": sorted(data["spec"]["non_live"]),
               "deferred_requirements": sorted(deferred)}
    files = {"delta.md": raw, "handoff.json": (json.dumps(handoff, indent=2) + "\n").encode()}
    archives = {spec_contract.safe_path(root, archive.relative_to(root) / name): content
                for name, content in files.items()}
    existing = {path: path.read_bytes() for path in archives if path.exists()}
    if any(content != archives[path] for path, content in existing.items()):
        raise ValueError("spec archive slug already belongs to a different change")
    if args.action == "spec-verify":
        if any(before != after for before, after in updates.values()) or existing != archives:
            raise ValueError("approved spec delta or archive has not been applied; run spec-sync")
        print("PASS: current specs and archive match the approved delta")
        if deferred:
            print("DEFERRED (not accepted live, kept at baseline): " + ", ".join(sorted(deferred)))
        return 0

    for path, (before, after) in updates.items():
        if before != after:
            atomic_bytes(path, after.encode("utf-8"))
    for path, content in archives.items():
        if path not in existing:
            atomic_bytes(path, content)
    print("PASS: synced specs and archived at " + str(archive.relative_to(root)))
    if deferred:
        print("DEFERRED (not accepted live, kept at baseline): " + ", ".join(sorted(deferred)))
    return 0


def accepted_live_result(run, data, contract_hash):
    """Return the live result accepted by live-gate and its criterion statuses."""
    result_path = run / "live-run" / "result.json"
    accepted = read_json(result_path.with_name("spec-acceptance.json"))
    if accepted != {"result_sha256": digest(result_path), "contract_sha256": contract_hash}:
        raise ValueError("live evidence changed after the acceptance gate; rerun live-gate")
    live = read_json(result_path)
    if live.get("contract_sha256") != contract_hash:
        raise ValueError("spec sync needs the accepted live result for the approved contract")
    criteria = {row["id"]: row["status"] for row in live.get("criteria", [])}
    if criteria.keys() != {c["id"] for c in data["acceptance"]["criteria"]}:
        raise ValueError("spec sync needs a live status for each declared criterion")
    return live, criteria


def atomic_bytes(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def stage_name(value):
    """A stage of the flow or one part of the approved split."""
    if value not in ("implement", "live-run", "docs", "commit", "merge") and not re.fullmatch(
            "implement-" + spec_contract.SLUG, value):
        raise argparse.ArgumentTypeError("unknown stage " + value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init", help="freeze helper/provenance and bind this worktree to a run")
    init.add_argument("--run-dir", required=True)
    init.add_argument("--flow")
    init.set_defaults(func=initialize)
    for action in ("spec-plan", "spec-approved", "spec-sync", "spec-verify"):
        spec = sub.add_parser(action)
        if action == "spec-verify":
            spec.add_argument("--against-base", action="store_true", help="check independent edits on the local base branch")
        spec.set_defaults(func=spec_gate)
    split = sub.add_parser("split-plan", help="write plan/stages.json from the approved split in project.json")
    split.add_argument("--check", action="store_true", help="only compare the file with the approved split")
    split.set_defaults(func=split_plan)
    preparation = sub.add_parser("prepare", help="generate/normalize candidate outputs before review and stable checks")
    preparation.add_argument("--group", choices=["implement", "docs", "final"], required=True)
    preparation.add_argument("--stage", type=stage_name, required=True)
    preparation.set_defaults(func=prepare)
    check = sub.add_parser("checks", help="run a project's declared commands, preserving failures")
    check.add_argument("--group", choices=["preflight", "implement", "docs", "final"], required=True)
    check.add_argument("--stage", type=stage_name, required=True)
    check.add_argument("--reuse", help="reuse a receipt only after confirming its environment is unchanged")
    check.add_argument("--fresh", action="store_true", help="execute every command for a bounded diagnostic rerun")
    check.add_argument("--wait", type=int, default=0, metavar="SECONDS", help="wait for CI up to this long")
    sub.add_parser("final-source", help="print the approved final source").set_defaults(func=final_source)
    check.set_defaults(func=checks)
    receipt = sub.add_parser("receipt", help="reject missing, failed or stale check evidence")
    receipt.add_argument("--group", choices=["preflight", "implement", "docs", "final"], required=True)
    receipt.add_argument("--stage", type=stage_name, required=True)
    receipt.set_defaults(func=check_receipt)
    context = sub.add_parser("identity", help="validate the contract and print source/contract identity")
    context.add_argument("--live", action="store_true", help="use the declared live product inputs")
    context.add_argument("--criterion", help="use this acceptance criterion's declared inputs")
    context.add_argument("--criteria", action="store_true", help="print all criterion identities in one stable snapshot")
    context.set_defaults(func=print_identity)
    gate = sub.add_parser("live-gate", help="accept recorded live evidence or an explicit dialog override")
    gate.set_defaults(func=live_gate)
    ui = sub.add_parser("ui-gate", help="require affected UI previews during implement; no-op for backend tasks")
    ui.set_defaults(func=ui_gate)
    tree = sub.add_parser("fingerprint", help="print the current project's input fingerprint")
    tree.add_argument("--live", action="store_true")
    tree.add_argument("--criterion")
    tree.set_defaults(func=print_identity)
    server = sub.add_parser("serve", help="supervise a foreground app until stopped; never daemonize the app")
    server.add_argument("--state-dir", required=True)
    server.add_argument("--cwd", default=".")
    server.add_argument("--ready-url", required=True)
    server.add_argument("--ready-timeout", type=float, default=60)
    server.add_argument("--lifetime", type=float, default=1800)
    server.add_argument("--unset-env", action="append", default=[])
    server.add_argument("argv", nargs=argparse.REMAINDER)
    server.set_defaults(func=serve)
    stop = sub.add_parser("stop", help="request shutdown without signalling a stored/reused PID")
    stop.add_argument("--state-dir", required=True)
    stop.set_defaults(func=request_stop)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        print("dev-spec: " + str(error), file=sys.stderr)
        sys.exit(1)
