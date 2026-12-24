#!/usr/bin/env python3
"""Checks specs: size, Evidence that points nowhere, IDs mentioned but defined nowhere, entries
without Evidence. Given the previous version (--old or --old-git), also lost IDs, growth and IDs
other specs refer to whose text got shorter. Long sentences and ';' are reported for information.

    check_spec.py <new spec.md or dir> --repo <repo root> [--old <spec.md or dir> | --old-git <rev>]
"""
import argparse
import pathlib
import re
import subprocess
import sys

# "- **WORK-R01.** text", "- **WORK-G01 (untested).** text", "- **FMT-S01** (title). text"
ENTRY = re.compile(r"^- \*\*([A-Z]+-[RSEG]\d+)(?: \([^)]*\))?\.?\*\*(?: \([^)]*\))?\.?\s*(.*)$")
SYMBOL = re.compile(r"^[A-Za-z_][\w.]*(?:\(\))?$")
ID = re.compile(r"\b([A-Z]+)-([RSEG])(\d+)\b")
ID_RANGE = re.compile(r"\b([A-Z]+)-([RSEG])(\d+)\s*[–-]\s*(?:(?:[A-Z]+-)?[RSEG])?(\d+)\b")
BARE_PATH = re.compile(r"(?:^|\s)((?:[\w.-]+/)+[\w.-]+|[\w-]+\.(?:go|py|ts|js|yaml|yml|json|sql|html|md|proto|sh))\b")
PATHLIKE = re.compile(r"^[\w./-]+(?:/[\w.-]+|\.[A-Za-z]{1,5})$")
CODE = re.compile(r"`([^`]+)`")
MAX_WORDS = 25


def spec_files(path):
    p = pathlib.Path(path)
    return sorted(p.rglob("spec.md")) if p.is_dir() else [p]


def entries(texts):
    """Returns {id: (text, [evidence lines])} over (name, text) pairs."""
    out = {}
    for _, body in texts:
        current = None
        for line in body.splitlines():
            m = ENTRY.match(line)
            if m:
                current = m.group(1)
                text, _, inline = m.group(2).partition("Evidence:")
                out[current] = (text.strip(), [inline] if inline.strip() else [])
            elif current and line.strip().startswith("Evidence:"):
                out[current][1].append(line.strip()[len("Evidence:"):])
            elif not line.startswith("  "):
                current = None
    return out


def read(files):
    return [(str(f), f.read_text(encoding="utf-8")) for f in files]


def read_git(repo, rev, new_path):
    """The spec.md files under new_path as they were at rev."""
    rel = pathlib.Path(new_path).resolve().relative_to(repo.resolve())
    names = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", rev, "--", str(rel)],
                           capture_output=True, text=True, check=True).stdout.split()
    return [(n, subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{n}"],
                               capture_output=True, text=True, check=True).stdout)
            for n in names if n.endswith("spec.md")]


def expand_ranges(text):
    """IDs named by ranges such as 'WORK-R05–R07'."""
    ids = set()
    for m in ID_RANGE.finditer(text):
        width = len(m.group(3))
        for n in range(int(m.group(3)), int(m.group(4)) + 1):
            ids.add(f"{m.group(1)}-{m.group(2)}{n:0{width}d}")
    return ids


def evidence_problems(ev_lines, repo):
    """Each ';' part of Evidence names a file (the first backticked token that is a repository file or
    looks like a path) and then symbols that must occur in it."""
    problems = []
    for ev in ev_lines:
        for part in ev.split(";"):
            tokens = CODE.findall(part)
            if not tokens:
                continue
            # A path may also be written without backticks: "internal/x.go — `Symbol`".
            bare = BARE_PATH.search(CODE.sub(" ", part))
            if bare:
                tokens.insert(0, bare.group(1))
            idx = next((i for i, t in enumerate(tokens) if (repo / t).is_file()), None)
            if idx is None:
                idx = next((i for i, t in enumerate(tokens) if PATHLIKE.match(t)), None)
                if idx is None:
                    # An abbreviation or a bare symbol cannot be checked against anything.
                    problems.append(f"no file path in '{part.strip()[:60]}'")
                else:
                    problems.append(f"no file {tokens[idx]}")
                continue
            text = (repo / tokens[idx]).read_text(encoding="utf-8", errors="replace")
            for sym in tokens[idx + 1:]:
                # Only identifiers are checked; SQL, selectors and prose in backticks are not symbols.
                sym = sym.lstrip("#")
                if not SYMBOL.match(sym):
                    continue
                name = sym.split(".")[-1].strip("()")
                if name and name not in text:
                    problems.append(f"{tokens[idx]}: no symbol {sym}")
    return problems


def sentences(text):
    plain = CODE.sub("X", text)
    return [s for s in re.split(r"(?<=[.!?])\s+", plain) if s.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("new", help="the spec.md or the directory of specs to check")
    ap.add_argument("--repo", required=True, help="repository root; Evidence paths are relative to it")
    ap.add_argument("--old", help="previous version: a spec.md or a directory")
    ap.add_argument("--old-git", metavar="REV", help="previous version: the same paths at this git revision")
    ap.add_argument("--specs", help="all specs of the project, for references (default: <repo>/specs)")
    ap.add_argument("--max-lines", type=int, default=350)
    ap.add_argument("--max-chars", type=int, default=12000, help="characters, not bytes")
    a = ap.parse_args()
    repo = pathlib.Path(a.repo)
    specs_dir = pathlib.Path(a.specs) if a.specs else repo / "specs"
    new_files = spec_files(a.new)
    new_texts = read(new_files)
    new = entries(new_texts)
    new_all = "\n".join(t for _, t in new_texts)
    failed = False

    for name, body in new_texts:
        lines, chars = body.count("\n") + 1, len(body)
        bad = lines > a.max_lines or chars > a.max_chars
        failed |= bad
        print(f"{'FAIL' if bad else 'ok  '} size {name}: {lines} lines, {chars} chars")

    # Every ID a spec mentions on its own must be defined somewhere; ranges are descriptions, not references.
    skip = {f.resolve() for f in new_files} | ({f.resolve() for f in spec_files(a.old)} if a.old else set())
    project = read([f for f in spec_files(specs_dir) if f.resolve() not in skip]) if specs_dir.is_dir() else []
    defined = set(entries(project)) | set(new) | expand_ranges(new_all)
    for name, body in new_texts:
        singles = {m.group(0) for m in ID.finditer(ID_RANGE.sub("", body))}
        for missing in sorted(singles - defined):
            failed = True
            print(f"FAIL {name}: {missing} is mentioned but defined in no spec")

    old_texts = None
    if a.old:
        old_texts = read(spec_files(a.old))
    elif a.old_git:
        old_texts = read_git(repo, a.old_git, a.new)
    if old_texts is not None:
        old = entries(old_texts)
        kept = set(new) | expand_ranges(new_all)
        lost = sorted(i for i in set(old) - kept if not re.search(re.escape(i) + r"(?!\d)", new_all))
        added = sorted(set(new) - set(old))
        print(f"IDs: old {len(old)}, new {len(new)}, added {len(added)}: {' '.join(added) or '-'}")
        if lost:
            failed = True
            print(f"FAIL lost IDs: {' '.join(lost)}")
        old_chars, new_chars = sum(len(t) for _, t in old_texts), len(new_all)
        if old_chars and new_chars > old_chars * 7 // 6:
            print(f"WARN grew from {old_chars} to {new_chars} chars (+{100 * (new_chars - old_chars) // old_chars}%): "
                  "look for statements made twice, unobservable details and restated neighbours")
        for eid in sorted(set(old) & set(new)):
            refs = [n for n, t in project if re.search(re.escape(eid) + r"(?!\d)", t)]
            old_words, new_words = len(old[eid][0].split()), len(new[eid][0].split())
            if refs and new_words < 0.6 * old_words:
                print(f"WARN {eid} is referenced from {', '.join(refs)} and shrank from {old_words} to "
                      f"{new_words} words: check it kept its meaning")
    else:
        print(f"IDs: {len(new)}")

    long_count, semi_count = 0, 0
    for eid, (text, ev) in sorted(new.items()):
        for p in evidence_problems(ev, repo):
            failed = True
            print(f"FAIL {eid} evidence: {p}")
        kind = eid.split("-")[1][0]
        if kind in "RE" and not ev:
            print(f"WARN {eid} has no Evidence: prove it or move it to Gaps")
        if kind == "S":
            continue
        for s in sentences(text):
            if len(s.split()) > MAX_WORDS:
                long_count += 1
                print(f"info long {eid}: {len(s.split())} words")
        if ";" in CODE.sub("X", text):
            semi_count += 1
    print(f"info: entries with sentences over {MAX_WORDS} words: {long_count}; entries with ';': {semi_count}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
