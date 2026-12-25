# /// script
# requires-python = ">=3.9"
# dependencies = ["lizard==1.26.2"]
# ///
"""Send the stage back when its change makes functions too complex or copies code.

`start` remembers the tree the stage begins with; `check` compares the current tree with it, uncommitted and
new files included. Old problems do not count: only what this stage made worse.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import lizard

JSCPD_VERSION = "5.4.4"
GROWTH = 3
SKIPPED = re.compile(r"(^|/)(tests?|__tests__|testdata|fixtures|vendor|node_modules|dist|build|\.afm)/"
                     r"|(_test\.\w+|\.(test|spec)\.\w+|\.min\.js|\.d\.ts|\.pb\.go)$|(^|/)(test_[^/]*|conftest)\.py$")
GENERATED = re.compile(r"Code generated .* DO NOT EDIT|@generated")
LONGEST_LINE = 2000  # bundles


def git(*args, env=None):
    return subprocess.run(["git", *args], check=True, capture_output=True, env=env).stdout


def snapshot():
    """Commit the working tree outside of any branch, without touching the index."""
    with tempfile.TemporaryDirectory() as directory:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(directory) / "index")}
        git("read-tree", "HEAD", env=env)
        git("add", "-A", "--", ":/", ":(top,exclude).afm", env=env)
        tree = git("write-tree", env=env).decode().strip()
    who = {**os.environ}
    for role in ("AUTHOR", "COMMITTER"):
        who.update({f"GIT_{role}_NAME": "complexity", f"GIT_{role}_EMAIL": "complexity@example.invalid"})
    return git("commit-tree", tree, "-p", "HEAD", "-m", "complexity snapshot", env=who).decode().strip()


def is_code(path):
    return bool(path and not SKIPPED.search(path) and lizard.get_reader_for(path))


def is_generated(text):
    return bool(GENERATED.search(text[:2000])) or any(len(line) > LONGEST_LINE for line in text.splitlines())


def functions(commit, path):
    """Cognitive complexity of each top-level function; what is nested in it counts as its own."""
    shown = subprocess.run(["git", "show", f"{commit}:{path}"], capture_output=True)
    text = shown.stdout.decode("utf-8", "replace")
    if shown.returncode or is_generated(text):
        return {}
    analyzer = lizard.FileAnalyzer(lizard.get_extensions(["cognitive"]))
    found = analyzer.analyze_source_code(path, text).function_list
    scores, outer, score, name = {}, 0, 0, ""
    for item in sorted(found, key=lambda f: (f.start_line, -f.end_line)):
        if item.end_line <= outer:
            score += item.cognitive_complexity
        else:
            outer, score = item.end_line, item.cognitive_complexity
            name = "(anonymous)" if "anonymous" in item.name else item.name
        scores[name] = max(scores.get(name, 0), score)
    return scores


def changed_files(base, current, stage):
    """Changed files and those of them that only a sibling part's ledger names: that part answers for them."""
    changed = git("diff", "--name-only", "--no-renames", "-z", base, current).decode().split("\0")
    ledger = stage / "ledger.json"
    own = ledger.read_text() if ledger.exists() else ""
    siblings = [p.read_text() for p in stage.parent.glob("*/ledger.json") if p != ledger]
    foreign = {p for p in changed if json.dumps(p, ensure_ascii=False) not in own
               and any(json.dumps(p, ensure_ascii=False) in text for text in siblings)}
    return [p for p in changed if p not in foreign], foreign


def worse_functions(base, current, changed, limit):
    paths = [p for p in changed if is_code(p)]
    before = {p: functions(base, p) for p in paths}
    after = {p: functions(current, p) for p in paths}
    gone = defaultdict(int)  # a function moved to another file is not a new one
    for path in paths:
        for name, score in before[path].items():
            if name not in after[path]:
                gone[name] = max(gone[name], score)
    worse = []
    for path in paths:
        for name, score in after[path].items():
            old = before[path].get(name, gone.get(name))
            if score > limit and (old is None or score - old >= GROWTH):
                worse.append({"file": path, "function": name, "before": old, "after": score})
    return sorted(worse, key=lambda item: -item["after"])


def jscpd():
    """Install jscpd once; parts that start together must not see a half-made copy."""
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "afm-complexity"
    ready = cache / f"jscpd-{JSCPD_VERSION}"
    if not ready.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as temporary:
            fresh = Path(temporary) / "jscpd"
            subprocess.run(["npm", "install", "--prefix", str(fresh), "--no-audit", "--no-fund",
                            f"jscpd@{JSCPD_VERSION}"], check=True, capture_output=True)
            try:
                fresh.rename(ready)
            except OSError:
                if not ready.exists():
                    raise
    return str(ready / "node_modules/.bin/jscpd")


def new_copies(base, directory, foreign):
    command = [jscpd(), "--baseline-from-ref", base, "--new-only", "--min-lines", "15",
               "--min-tokens", "100", "--reporters", "json", "--output", str(directory), "."]
    report = directory / "jscpd-report.json"
    report.unlink(missing_ok=True)
    result = subprocess.run(command, capture_output=True, text=True)
    if not report.exists():
        raise RuntimeError("jscpd wrote no report: " + (result.stderr or result.stdout)[-500:])
    copies = []
    for clone in json.loads(report.read_text())["duplicates"]:
        sides = [clone["firstFile"], clone["secondFile"]]
        if clone.get("isNew") and all(
                is_code(side["name"]) and side["name"] not in foreign and not is_generated(Path(side["name"]).read_text(errors="replace"))
                for side in sides):
            copies.append({"file": sides[0]["name"], "function": "", "lines": clone["lines"],
                           "places": [f"{side['name']}:{side['start']}-{side['end']}" for side in sides]})
    return copies


def accepted(directory):
    """Exceptions a reviewer agreed to: {file, function, after or lines, reason, reviewer}."""
    path = directory / "accepted.json"
    items = json.loads(path.read_text()) if path.exists() else []
    for item in items:
        if not str(item.get("reason", "")).strip() or not str(item.get("reviewer", "")).strip():
            raise RuntimeError("accepted.json: every exception needs a reason and the reviewer's task id")
    return items


def allowed(problem, exceptions):
    size = "lines" if "lines" in problem else "after"
    return any(e.get("file") == problem["file"] and e.get("function", "") == problem["function"]
               and problem[size] <= e.get(size, 0) for e in exceptions)


def describe(problem):
    if "places" in problem:
        return f"copied code, {problem['lines']} lines: {' and '.join(problem['places'])}"
    was = "new" if problem["before"] is None else f"was {problem['before']}"
    return f"{problem['file']} {problem['function']}: complexity {problem['after']} ({was})"


def check(directory, limit):
    base = (directory / "base").read_text().strip()
    current = snapshot()
    changed, foreign = changed_files(base, current, directory.parent)
    problems = worse_functions(base, current, changed, limit) + new_copies(base, directory, foreign)
    exceptions = accepted(directory)
    left = [p for p in problems if not allowed(p, exceptions)]
    (directory / "report.json").write_text(json.dumps({"limit": limit, "problems": left}, indent=2) + "\n")
    if not left:
        print(f"PASS: no function got too complex, no copied code; exceptions: {len(problems)}")
        return 0
    history = directory / "returned.jsonl"
    with history.open("a") as stream:
        stream.write(json.dumps(left) + "\n")
    print(f"The change made the code harder to read (limit {limit}, growth from {GROWTH}):")
    print("\n".join("- " + describe(p) for p in left))
    print("Follow 'Complexity' in the coordinator protocol: simplify or explain, then ask the simplicity reviewer.")
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "check"])
    parser.add_argument("--limit", type=int, default=15, help="0 turns the check off")
    args = parser.parse_args()
    if not args.limit:
        return 0
    os.chdir(git("rev-parse", "--show-toplevel").decode().strip())
    directory = Path(os.environ["AFM_STAGE_DIR"]) / "complexity"
    directory.mkdir(parents=True, exist_ok=True)
    if args.action == "check":
        return check(directory, args.limit)
    if not (directory / "base").exists():
        jscpd()  # fail before the work, not after it
        (directory / "base").write_text(snapshot() + "\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or b""
        print(f"Complexity was not measured: {error} {detail.decode('utf-8', 'replace')}\n"
              "This is not a defect of the code: do not change it, tell the user.", file=sys.stderr)
        sys.exit(1)
