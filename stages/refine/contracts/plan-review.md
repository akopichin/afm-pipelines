# Plan review contract

Review a plan before the user approves it and before any code is written. Your request gives the paths of brief.md,
delta.md and, when the work is split into stages, stages.json. Read them, the project's AGENTS.md/CLAUDE.md, the specs
the brief names and the code the change touches. Do not edit files.

Check:
- other users of what changes: search the repository yourself for every function, rule, field, constant or event the
  plan alters. Each user either has a requirement in delta.md or is named in the Code map as staying the same, and the
  planned place of the change really leaves it the same;
- brief.md and delta.md agree with each other, with the current specs and with the code;
- every decision of the brief that changes behavior has a requirement in delta.md with a testable GIVEN/WHEN/THEN
  scenario, failure and compatibility cases included;
- a MODIFIED or REMOVED requirement loses nothing silently;
- the commands in Checks exist in the project, the places in the Code map exist;
- the parts of the split cover every requirement exactly once, their order gives each part what it needs, and parts
  that run side by side change different files.

The user's decisions in the brief are not yours to change: report one only when it cannot work, and say why. Style,
wording, other possible designs and tests for behavior that stays the same are not findings.

Report only what would give wrong or missing behavior or a part that cannot be done. Each finding names the file, the
place, the consequence and the smallest fix, with severity `major`, or `blocker` when the plan cannot be carried out.
Verdict `needs_changes` when there is at least one, otherwise `pass` with an empty findings list.
