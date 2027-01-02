---
name: afm-dev-planning
description: Discover a project change and write a grounded implementation and acceptance plan for the AFM dev pipeline. Use during planning, not ordinary implementation or product UI acceptance.
---

# Development planning

Read the user's task, applicable AGENTS.md files, contribution guide, build commands,
and the relevant code before proposing implementation. Reuse answers already given.
Use ordinary written planning by default. Do not offer visual grooming or ask a
planning-mode question. Recover saved choices and workshop state on resume. Ask
questions only when scope or acceptance still materially depends on an unknown.
Keep related questions together and record the answers.

Prefer the smallest coherent design that meets the confirmed behavior. Identify
real integration points, existing primitives, tests, documentation and any risky
boundaries. Split the work into sections with stable task IDs, one writer and a
file grant per task. Specify observable acceptance, focused tests and the full
project checks, including who runs each check. Define a real product scenario
with setup, expected observations, evidence and cleanup.
Assign initial sections to backend/frontend writers. Leave `opus`,
`rescue-architect` and `fabula` unassigned, even for complex or cross-subsystem
work: the afm-dev-escalation skill activates them. Map their profiles in
`review.escalation_profiles` and reserve helper budget for that route.

## Facts before the plan

For a reported bug, first make it happen: run the reported case on the current code
with a test that checks the right result and fails. Move the test out of the project
at once, to `$AFM_STAGE_DIR/repro/<its path in the project>`, under a name that
replaces no file. Put the case, the wrong result, the path of the saved test and the
place to copy it to into the task that fixes the bug. If the result is right, there is
nothing to fix yet: tell the user what you ran and ask where they saw it. If the case
cannot be run here, say so and why in the plan. Then look for the same cause in other
places and name them to the user as part of the scope.

For every function, rule, field, constant or event the change alters, search the whole
repository for its other users, and `specs/` for the requirements that describe them.
List them in dev-plan.md under `Also used by`, each with one outcome:

- changes: the delta has its requirement, and the user hears about it;
- stays: the change is made in a place this user does not share.

One scenario is one automated test, in the place where its rule is decided; name the
closest existing test to copy. Callers that only pass the result on get no tests, and
neither does behavior that stays as it is. Live criteria are chosen separately.

## Plan details

Explain WHAT changes and WHY for every implementation section/task, visual step,
changed function, contract and planned check. Keep the current step's What/Why
visible; other steps need their own explanations, not a shared first-step preamble.
Name real source symbols and signatures, contract differences, preserved behavior
and material tradeoffs. Distinguish observed code from proposed design and checks
from completed verification. Explain categories with no applicable changes.

The user decides how the work is divided into stages; you propose it in the plan and change it
until they approve. See Split in the project contract.

## Independent review before approval

The user must see a plan that is already checked. When dev-plan.md, project.json and
delta.md are finished and spec-plan passes, and before rendering C4 or sealing the
workshop, spawn one read-only helper with the profile of the correctness review. Its
instruction names the review skills and the `Plan before approval` section of
`afm-dev-stage-verify/SKILL.md`, and the absolute paths of the three files. Check each
finding against the code and correct the plan where it is right; ask the user when a
correction needs their decision. After corrections send the previous findings to one
fresh helper; two reviews are the limit. Count both in the projected helper count.

Write `plan-review.md`: task ID and verdict of each review, each finding with its
disposition, and the SHA-256 of the three files the last review read and of their final
versions. Tell the user in the approval question, in one or two sentences, what the review
changed and which findings you did not accept and why. If the user's answer then changes a
requirement, the scope or a section, have the plan reviewed once more before asking
again. Changed wording needs no review.

## Approval

Discuss the written plan through the ordinary AFM dialog and obtain its single
plan approval. Before approval follow bootstrap/planning/C4.md: create grounded
architecture images from the finished plan and include their exact presentation
in that question. Default to one primary After image and a Before/After link table.
Use C2 for container boundaries, C3 for components and C4 only for meaningful code
detail; keep views focused and explain inapplicable levels. A non-architectural
change may record an honest skip_reason. Bind the real question to the generated
images and retain older revisions. No mode choice, workshop, browser feedback or
readiness click is required. Keep the same discovery and acceptance work.

Only when explicitly requested by the user or resuming an existing visual session,
use the frozen bootstrap/planning/README.md for the preserved workshop protocol.
Publish the baseline and proposal early, update them with the plan during dialogue,
and answer step/element/global comments in their original threads. Match the AFM
theme. Preserve checkpoints, drafts and exact revision identity across resume.
The page's readiness button leads to the existing one AFM approval dialog; it is
not approval. Do not act as the human. The flow owns paths, gates and sealing.

Choose acceptance interfaces by changed observable behavior: API, CLI, library,
UI or documentation, combining them for mixed tasks. Explain the selection and
omissions in the contract. Backend-only work needs no product UI acceptance
protocol; optional architectural grooming is a separate choice. When UI
is affected, read the sibling `../afm-ui-acceptance/SKILL.md` and select behavior,
visual or prototype mode with bounded affected surfaces/states. A backend file
can affect a UI journey; frontend files alone do not justify a full theme sweep.
Keep the plan concise: decisions, atomic criteria, owned work and check ownership;
reference shared protocols instead of copying them into every task.

For mixed backend/UI work, give each implement/docs command and live criterion a
reviewed dependency scope where possible. Include shared code, build/configuration
and ignored inputs; document why any whole-tree fallback is necessary. Assign one
owner per broad check and distinguish a representative early preview from final
acceptance. Plan compatible observations as browser batches while preserving atomic
criterion IDs. Do not multiply the full acceptance matrix across implementation,
review and live stages when matching actual evidence can be reused.

The flow defines the plan paths, project.json schema, approval, review budget,
delegation and commit behavior. Use those contracts rather than creating a
second plan or dispatching native subagents. Explain assumptions and tradeoffs
before the single plan approval dialog. Material changes after approval require
renewed approval; routine corrections within approved scope do not.
