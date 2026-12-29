#!/usr/bin/env python3
"""Prepares what a reviewer of a spec change reads instead of whole specs: for every spec changed since a
revision, the entries whose text changed (old and new side by side), the new and removed entries, and every
reference to an ID that the change added, with the text of the entry it points to. With --dups, lists the
constants and environment variables that the text (not Evidence) of several specs names: candidates for one
fact written in two places.

    review_pack.py --repo <root> --old-git <rev> --out <dir> [--specs specs] [--dups]

Writes <dir>/index.md (counts per spec), <dir>/<spec>.md per changed spec and, with --dups, <dir>/dups.md.
"""
import argparse
import pathlib
import re
import subprocess
import sys

# afm checks the hash of its package cache: a __pycache__ written there blocks the next run.
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_spec import ENTRY, ID  # noqa: E402

CODE = re.compile(r"`([^`]+)`")
# Names that usually carry one fact (a number or a setting): constants with a telling suffix, ENV_VARS.
FACT_NAME = re.compile(r"^(?:[a-z][A-Za-z0-9]*(?:Timeout|Interval|TTL|Limit|Size|Max|Min|Delay|Period|Retries|Batch)"
                       r"[A-Za-z0-9]*|[A-Z][A-Z0-9]*_[A-Z0-9_]+)$")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def parse(body):
    """Returns {id: entry text with its continuation lines} in file order."""
    out, current = {}, None
    for line in body.splitlines():
        m = ENTRY.match(line)
        if m:
            current = m.group(1)
            out[current] = [line.strip()]
        elif current and line.startswith("  ") and line.strip():
            out[current].append(line.strip())
        else:
            current = None
    return {k: "\n".join(v) for k, v in out.items()}


def norm(text):
    return " ".join(text.split())


def refs(text):
    return {m.group(0) for m in ID.finditer(text)}


def spec_name(path):
    return path.removeprefix("specs/").removesuffix("/spec.md").replace("/", "__") or "root"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--old-git", required=True, metavar="REV")
    ap.add_argument("--out", required=True)
    ap.add_argument("--specs", default="specs")
    ap.add_argument("--dups", action="store_true")
    a = ap.parse_args()
    repo, out = pathlib.Path(a.repo), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    paths = sorted(str(p.relative_to(repo)) for p in (repo / a.specs).rglob("spec.md"))
    new_texts = {p: (repo / p).read_text(encoding="utf-8") for p in paths}
    every = {}
    for p, body in new_texts.items():
        for eid, text in parse(body).items():
            every[eid] = (p, text)

    changed = git(repo, "diff", "--name-only", a.old_git, "--", a.specs).split()
    index = ["| Спека | Изменено | Новых | Удалено | Новых ссылок |", "|---|---|---|---|---|"]
    for p in sorted(set(changed)):
        if not p.endswith("spec.md"):
            continue
        try:
            old = parse(git(repo, "show", f"{a.old_git}:{p}"))
        except subprocess.CalledProcessError:
            old = {}
        new = parse(new_texts.get(p, ""))
        lines = [f"# {p}", ""]
        mod = [i for i in new if i in old and norm(new[i]) != norm(old[i])]
        added = [i for i in new if i not in old]
        removed = [i for i in old if i not in new]
        link_rows = []
        for i in new:
            for r in sorted(refs(new[i]) - refs(old.get(i, "")) - {i}):
                target = every.get(r)
                link_rows.append((i, r, f"{target[0]}: {target[1]}" if target else "ID не определён ни в одной спеке"))

        lines += ["## Изменённые записи", ""]
        for i in mod:
            lines += [f"### {i}", "", "Было:", "", old[i], "", "Стало:", "", new[i], ""]
        lines += ["## Новые записи", ""]
        for i in added:
            lines += [f"### {i}", "", new[i], ""]
        lines += ["## Удалённые записи", ""]
        for i in removed:
            lines += [f"### {i}", "", old[i], ""]
        lines += ["## Новые ссылки", "", "Ссылка добавлена в запись слева; справа — текст записи, на которую она указывает.", ""]
        for i, r, target in link_rows:
            lines += [f"- {i} → {r}: {target}"]
        (out / f"{spec_name(p)}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        index.append(f"| {p} | {len(mod)} | {len(added)} | {len(removed)} | {len(link_rows)} |")
    (out / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")

    if a.dups:
        names = {}
        for p, body in new_texts.items():
            for line in body.splitlines():
                if line.strip().startswith("Evidence:"):
                    continue
                for tok in CODE.findall(line):
                    if FACT_NAME.match(tok):
                        names.setdefault(tok, {}).setdefault(p, line.strip())
        rows = ["# Имена, которые текст нескольких спек называет вне Evidence", "",
                "Кандидаты на один факт в двух местах: оставьте факт у владельца, у остальных — ссылку на его ID.", ""]
        for tok, where in sorted(names.items()):
            if len(where) > 1:
                rows += [f"## `{tok}`", ""] + [f"- {p}: {line}" for p, line in sorted(where.items())] + [""]
        (out / "dups.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"review_pack: {out}/index.md")


if __name__ == "__main__":
    main()
