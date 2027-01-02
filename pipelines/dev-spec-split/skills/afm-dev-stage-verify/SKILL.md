---
name: afm-dev-stage-verify
description: Checklists for the dev-spec AI verify step of the plan, implement, integrate, live-run and docs stages. Use when the flow's verify prompt names a stage section, or when reviewing a plan before its approval; not for other helper reviews or implementation.
---

# dev-spec stage verify

Verify agents do not inherit stage skills. Before reviewing, read these files
from the same library (`$AFM_PIPELINE_DIR/skills/`):

- `afm-review-work/SKILL.md` and `afm-check-evidence/SKILL.md`;
- `delta-spec-contract/SKILL.md`;
- `afm-dev-escalation/SKILL.md` for the plan, implement, integrate and live-run sections;
- `afm-ui-acceptance/SKILL.md` only when project.json selects UI acceptance.

Use the injected verify result contract. Apply only the section the flow names;
it defines the scope. Stay read-only, report missing evidence truthfully and do
not demand wording polish, ceremonial requests to unselected roles or reviews
the risk policy did not select. A summary reply alone is not a result.

## Plan before approval

For the helper that reviews `dev-plan.md`, `project.json` and `delta.md` before the
user sees them. Approval, C4 and the question do not exist yet: their absence is not a
finding. Read the code the change touches and apply the Delta, Fit, final source,
Acceptance, Scopes, Split and Escalation items of the Plan section below. Also check:

- other users of what changes: search the repository yourself for every function, rule,
  field, constant or event the plan alters. Each user has a requirement in the delta or
  stands under `Also used by` as staying, and the planned place of the change really
  leaves it the same;
- where the plan relies on a value it does not produce - absent, empty, zero, a
  default - open the code that fills this value: the case must be able to happen there;
- a MODIFIED or REMOVED requirement loses nothing silently;
- a reported bug has a saved failing test, or the reason why it could not be run.

The user's recorded decisions are not yours to change: report one only when it cannot
work, and say why. Tests for behavior that stays the same are not findings.

## Plan

The plan was reviewed before approval. When `plan/plan-review.md` has a committed helper
result, every finding has a disposition, and the SHA-256 of `dev-plan.md`, `project.json`
and `delta.md` match the files that review read, check only the approval, the
consultations, C4 and the planning mode. When a file changed after that review, check the
change against the disposition or the user's answer that explains it. Without such a
review check everything below.

Inspect `plan/dev-plan.md`, `project.json`, `approval.md`, `delta.md` and any
consultation evidence via the paths in the stage summary.

- Delta: check it against source behavior, material task decisions and the
  scenario/check mappings, or verify the reason for no delta.
- Fit: task fit, requirement/prototype coverage, real integration points,
  repo-required commands, justified review budget, executable live acceptance.
- Check the approved final source. For GitHub Actions, inspect the declared
  repository workflow, branch push trigger, required job names and coverage of
  project checks. Confirm the plan discloses the candidate branch publication.
- Acceptance: interface selection, atomic criteria, justified UI mode/surfaces;
  no visual protocol for backend-only work, no blanket palette sweep for a
  local interaction fix.
- Scopes: input dependency coverage including build/configuration inputs;
  uncertain scopes use the whole tree. One owner per broad check; flag
  unjustified duplicate full suites or blanket stress/mutation passes.
- Consultations: selected ones have committed helper results with task/request
  IDs and dispositions; profile mappings and helper/check budgets fit.
- Escalation: apply the escalation skill's audit checklist to plan ownership and
  `review.escalation_profiles` bindings.
- Split: `project.json` split is the one the human approved last, each part leaves the
  product working and its `task` is enough for a stage that does not see the dialog.
- Every plan section/task explains WHAT and WHY with real symbols/contracts and
  honest planned checks.
- C4: inspect c4.json, c4-manifest.json and the actual bound approval
  question/answer. Views describe the real affected scope at the named level,
  reference actual source and task IDs, and the exact generated presentation is
  in the question the human approved. Before/After reflects the plan, not a
  synthetic example. A skip_reason is valid only when no view would help.
  Question binding is evidence of presentation, not human approval.
- Planning mode: ordinary written planning needs no grooming choice, workshop,
  browser feedback or readiness. If grooming-choice.json exists, validate its
  actual AFM question/answer and respect the choice. For a requested/resumed
  workshop inspect grooming.json, grooming-checkpoint.json and
  grooming-approval.json: visual task IDs, sources and explanations match
  dev-plan.md, comments are answered in their own threads, and the exact
  displayed revision/plan/project bytes have explicit human AFM approval.

## Implement

Inspect the actual change against the approved plan, delta and project
contract, plus linked team-review and check evidence.

The scope is the plan sections named in the stage's task. For a part of a split, read the
baseline from the earlier parts' summaries. Sections of other parts, their files and a missing
`ui-preview.json` are not findings; edits outside the part's sections are.

- Required task and scenario coverage; each changed file belongs to an approved task.
- Each section was reviewed by correctness, tests and spec, by the plan's minimum, and by the
  reliability, design and security reviewers its diff calls for; team-review.md gives the reason.
  Other unselected reviewers are not missing work.
- UI selected: inspect `ui-preview.json`, actual observations and selected
  prototype/reference pairs. Backend-only work needs no previews.
- Apply the afm-review-work threshold to baseline and newly reported defects.
- Temporary reviews/diagnoses have committed helper results and IDs; canonical
  request IDs have linked replies. Board completion does not prove a reply_to
  wait was answered. Recorded cancellations need accepted evidence and must not
  hide outstanding review work.
- Apply the escalation skill's audit checklist.

## Integrate

Each part of the split was verified in its own stage; do not repeat that. Inspect:

- calls and data between parts, and plan tasks or delta scenarios that no part covered;
- the repairs of this stage: diff, regression evidence and independent committed review;
- `implement/team-progress.json` and `team-review.md` cover every part, with repair counts and paths;
- UI selected: `ui-preview.json` covers every selected surface on the final tree;
- the escalation skill's audit checklist, when there were repairs.

## Live-run

Inspect `live-run/result.json`, `execution_summary.md`, the approved live
scenario, actual observations and any team-progress.json/live-repair-review.md.

- The result describes the current inputs and contract. Inspect every criterion
  row, its evidence and input scope; unchanged criterion identities may reuse
  actual prior observations, never unexecuted steps.
- PASS needs all required criteria. NOT_APPLICABLE needs the reviewed
  `live.required: false` justification. WAIVED rows need their original scoped
  user authorization; ACCEPTED_WITH_EXCEPTIONS is not PASS.
- An explicit FAIL override: inspect the recorded failed/blocked steps and actual
  evidence without demanding a successful scenario. A verified override accepts
  its recorded failure, not missing or fabricated evidence.
- The report covers each planned scenario with observed outcomes and evidence,
  discloses test doubles and unexecuted coverage, separates live-run fixes from
  earlier implementation and makes no unsupported pass counts or claims.
- No repairs: do not demand repair artifacts or helpers. Repairs: inspect their
  diff, regression evidence, current declared checks and independent committed
  review of the repaired candidate; implement-stage approval predating them is
  insufficient. Apply the escalation skill's audit checklist and reject pending
  writer/reviewer work or acceptance defects hidden behind a summary.

## Docs

- The documentation diff matches actually implemented behavior and the
  project's requirements; required Docs notes are covered.
- No product code changed in this stage.
- Synced specs and archive match the accepted delta; deferred requirements, if
  any, are reported to the user as unpublished behavior.
- Report factual mismatches and missing required docs; wording taste is
  non-blocking. Reuse recorded docs build evidence for unchanged inputs.
