"""Check the plan refine wrote: requirement IDs in delta.md, the stage plan and the plan review.

Usage: check_plan.py <stage dir> [<reviewer profile>|none], from the project root.
AFM checks the general rules of a stage plan: known templates, no cycles. What the parts mean is known only here.
"""

import json
import re
import sys
from pathlib import Path

ID = re.compile(r"\b[A-Z][A-Z0-9]*-[RSEG]\d+\b")
REQUIREMENT = re.compile(r"^###\s.*?\b([A-Z][A-Z0-9]*-R\d+)\b", re.M)


def prefix(name):
    return name.split("-")[0]


def id_problems(delta, in_specs):
    """IDs that lead nowhere. An ID with a prefix this project does not use belongs to another repository."""
    found, in_delta, section = [], set(), ""
    for line in delta.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif line.startswith("###"):
            heading = ID.search(line)
            if not heading:
                continue
            name = heading.group()
            in_delta.add(name)
            if section in ("MODIFIED", "REMOVED") and line.startswith("### ") and in_specs and name not in in_specs:
                found.append(f"{name} is {section} but no spec has it")
            if section == "ADDED" and name in in_specs:
                found.append(f"{name} is ADDED but the specs already have it: take a free number or move it to MODIFIED")
    known = in_delta | in_specs
    prefixes = {prefix(name) for name in known}
    for name in dict.fromkeys(ID.findall(delta)):
        if name not in known and prefix(name) in prefixes:
            found.append(f"{name} is mentioned in delta.md but defined nowhere")
    return found


def double_work(delta, brief):
    """Scenarios and tests that check a rule once more where it is only used. Each costs the writer a test."""
    owner, rules, links, scenarios = "", None, {}, {}
    for line in delta.splitlines():
        names = [name for name in ID.findall(line) if "-R" in name]
        if line.startswith("### ") and names:
            owner, rules = names[0], links.setdefault(names[0], set())
        elif line.startswith("####"):
            heading, rules = ID.search(line), set()
            if heading:
                scenarios[heading.group()] = (owner, rules)
        elif rules is not None:
            rules.update(names)
    tested, found = {owner for owner, _ in scenarios.values()}, []
    # a scenario that names no rule is judged by the links of its requirement
    repeats = [name for name, (owner, own) in scenarios.items() if ((own or links.get(owner, set())) - {owner}) & tested]
    if repeats:
        found.append(f"{', '.join(repeats)} check again a rule that already has its scenarios: delete them, keep the "
                     "requirement with its link")
    callers = {name for name, used in links.items() if name not in tested and used & tested}
    planned = [name for line in brief.splitlines() if "_test." in line and not re.search(r"-S\d", line)
               for name in ID.findall(line) if name in callers]
    if planned:
        found.append(f"the Code map plans tests for {', '.join(dict.fromkeys(planned))}, which only use a tested rule: delete "
                     "these tests. Existing tests whose expected values change stay")
    return found


def before(stages, stage_id):
    """Every stage that is finished when stage_id starts."""
    seen, queue = set(), [stage_id]
    while queue:
        for name in stages.get(queue.pop(), {}).get("depends_on") or []:
            if name not in seen:
                seen.add(name)
                queue.append(name)
    return seen


def split_problems(plan, delta):
    stages = {stage["id"]: stage for stage in plan["stages"]}
    parts = [name for name, stage in stages.items() if stage.get("template") == "implement"]
    joins = [name for name, stage in stages.items() if stage.get("template") == "integrate"]
    if not parts:
        return ["no `implement` stage: nothing would be built"]
    found = [f"`{name}` has no task" for name in parts if not (stages[name].get("task") or "").strip()]
    tasks = "\n".join(stages[name].get("task") or "" for name in parts)
    for requirement in dict.fromkeys(REQUIREMENT.findall(delta)):
        if not re.search(rf"\b{requirement}\b", tasks):
            found.append(f"{requirement} of delta.md is in no task; write each requirement ID in full")
    if len(parts) > 1 and len(joins) != 1:
        found.append(f"{len(parts)} parts need exactly one `integrate` stage after them, the plan has {len(joins)}")
    for join in joins:
        missed = [name for name in parts if name not in before(stages, join)]
        if missed:
            found.append(f"`{join}` does not wait for: {', '.join(missed)}")
    return found


def review_problems(folder):
    """The review counts only when it names a helper that really worked in this run."""
    review = folder / "plan-review.md"
    helpers = re.findall(r"\bt-[0-9a-f]+\b", review.read_text("utf-8")) if review.exists() else []
    if any((folder.parent / "assistants" / helper).is_dir() for helper in helpers):
        return []
    return ["no plan review: follow `Plan review` in refine.md and write plan-review.md with the reviewer's task id"]


def main():
    folder = Path(sys.argv[1]).resolve()
    reviewer = sys.argv[2] if len(sys.argv) > 2 else "none"
    try:
        delta = (folder / "delta.md").read_text("utf-8")
        in_specs = {name for file in Path("specs").rglob("*.md") for name in ID.findall(file.read_text("utf-8"))}
        found = id_problems(delta, in_specs) + double_work(delta, (folder / "brief.md").read_text("utf-8"))
        plan = folder / "stages.json"
        if plan.exists():
            found += split_problems(json.loads(plan.read_text("utf-8")), delta)
        if reviewer != "none":
            found += review_problems(folder)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        found = [f"cannot read the plan: {error!r}"]
    if not found:
        print("The plan is consistent.")
        return 0
    print("The plan cannot be carried out as written:")
    for problem in found:
        print(f"- {problem}")
    print("Correct the files. Ask the user again only if what they approved has to change.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
