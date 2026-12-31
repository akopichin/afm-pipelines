"""Check that the stage plan refine wrote can deliver the approved delta.

AFM checks the general rules of a plan: known templates, no cycles. What the parts mean is known only here.
"""

import json
import re
import sys
from pathlib import Path

REQUIREMENT = re.compile(r"^###\s.*?\b([A-Z][A-Z0-9]*-R\d+)\b", re.M)


def before(stages, stage_id):
    """Every stage that is finished when stage_id starts."""
    seen, queue = set(), [stage_id]
    while queue:
        for name in stages.get(queue.pop(), {}).get("depends_on") or []:
            if name not in seen:
                seen.add(name)
                queue.append(name)
    return seen


def problems(plan, delta):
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


def main():
    folder = Path(sys.argv[1])
    plan = folder / "stages.json"
    if not plan.exists():
        print("No stage plan in this flow, nothing to check.")
        return 0
    try:
        found = problems(json.loads(plan.read_text("utf-8")), (folder / "delta.md").read_text("utf-8"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        found = [f"cannot read the plan: {error!r}"]
    if not found:
        print("The stage plan covers the delta.")
        return 0
    print("stages.json does not carry out the approved plan:")
    for problem in found:
        print(f"- {problem}")
    print("Correct stages.json to match the split the user approved. Ask the user again only if the split itself has to change.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
