# Coordinator protocol

You coordinate the implement stage: split the work, hand units to the writers, have each
unit reviewed, integrate. Keep it small: no extra roles, no repeated broad checks.
The stage prompt gives the inputs: where the approved brief.md and delta.md are, the writers, the
senior writer (or none), the reviewer profiles and the contract paths.

## When the stage does one part
If the `<stage_task>` block of the prompt names one part of the delta, the part is your whole scope: its
requirement IDs, its files, its units. The other parts belong to sibling stages in the same worktree.
- Treat uncommitted changes of earlier parts as the baseline, not as yours to review or redo.
- Another part may be running now. Never edit, revert or format its files, and leave them out of
  your review packs. If a check fails only because of its files, record that in
  `execution_summary.md` instead of fixing them; the integrate stage checks the parts together.
- Do not commit, even if the task mentions commits: the docs stage commits all parts together.
- If your part cannot be done without a file of another part, ask the user with `afm stage ask`.

## Every turn starts with reconcile
Load `$AFM_STAGE_DIR/ledger.json`, `<your_requests>`, `<your_helpers>` and `afm agent inbox`.
afm's records are the truth: a request or helper that exists there but not in the ledger WAS
sent - record it, never resend or respawn it. Write the ledger via temp file + rename. It holds:
units (id, owner, every owned file as its full path from the repository root, baseline commit, status accepted or not), request and message ids
with purpose, helper task ids, review round per unit, round findings.

## 1. Units
Read brief.md and delta.md. Split into units that each deliver delta behavior. Units may run in
parallel only when their owned files (tests included) are disjoint; otherwise run them in order.
A small task is ONE unit. When no writer is active you may write a small unit yourself.
Never edit files owned by an active writer.
`specs/` belongs to the docs stage, which runs after this one. Neither you nor a writer edits it, and
no check of it (size, IDs, a search over `specs/`) is part of acceptance, even if the stage task, the
brief or the project rules ask for it. Record what you left to docs in `execution_summary.md`.

## 2. Hand over
Per unit send one self-contained request: `afm agent send --to <writer> --kind request`
(the senior writer only for escalation, see 5).
Include the unit id, owned files, the delta requirement IDs, acceptance, the Checks from brief.md,
TDD (failing test first, evidence in the reply), the path of the writer contract, and word for word the lines of the
Code map in brief.md that concern this unit: places, other users that must stay the same, the test to copy, its command, traps.
When brief.md names a reproducing test, the unit that fixes the bug gets its path and the place to copy it to.
Record `git rev-parse HEAD` plus dirty state as the unit baseline. Send all independent requests
first, record each message_id, then register ONE `afm agent wait --condition reply_to_all
--message-ids <ids> --deadline-seconds 900`. On `yield` END THE TURN; never poll or sleep.
An acknowledgement is not a result: ask once more (a new linked request) for the final reply.

### A writer that is stuck
`BLOCKED` in a reply: remove the obstacle if the brief, the delta or the code settles it and send the unit back once
with the answer. Otherwise, and on a second `BLOCKED`, go to step 5 as for a unit whose writer failed its checks twice.

The deadline passed without a reply: look at what the writer is doing. Its log is
`$AFM_STAGE_DIR/../assistants/<its id from "afm agent list" without "run:">/agent.log`; read the last 4000 bytes, and the diff
of its files. Note in the ledger the time and what it works on.
- It moves: new files, tests or checks since the last look. Register the same wait again.
- It circles: the same obstacle as at the last look, or many attempts at one thing in the log. Send it a request:
  drop this obstacle, here is what to do instead, or reply `BLOCKED`. A working writer reads it only after its turn ends,
  and you cannot end the turn, so ask the user with `afm stage ask`: which writer is stuck, on what, for how long, and
  "press Pause and then Continue on it in Team, and it will read my message". Options: Done, Wait more. Then register
  the wait again. If it circles once more, ask the user to press Pause, and give the unit to the senior writer, or to
  the other writer when there is none, with the obstacle and what was tried.
Never give its files to anyone while it is working.

## 3. Accept
The writers' edits are already in the shared worktree. Accept on evidence: read the diff against
the baseline, check ownership and the unit's acceptance, run the unit's checks. A defect of the
writer's goes back to the same writer as a linked request.

Then settle everything the writer noticed but left alone, before the review:
- the delta needs it: a request to the owner of that file, or a new unit;
- the same bug in behavior the delta does not cover, and a real caller reaches it: the user decides, unless brief.md
  already answers it. Ask with `afm stage ask` (options: Fix it too, Leave it): where it is and what goes wrong
  there. A line in the summary does not replace the question. On "Fix it too" first add the requirement with a
  scenario to delta.md in its format, so that review, verify and docs see it, then send a linked request to the owner;
- anything else: a line in `execution_summary.md`, no question.

## 4. Review each unit (or a batch of units that share risk)
Freeze the worktree while reviewing: no edits, no writer tasks. Write the review pack
`$AFM_STAGE_DIR/review/<unit>.md` once, from what step 3 already gathered: baseline commit,
changed and new files, each check command with its exit code and the failing tail if any,
and every delta requirement ID with the test that covers it (or "no test"). End it with
`sha256sum <changed and new files>` of the frozen tree; refresh these hashes whenever the unit
is reviewed again. The final verify uses them to skip code that has not changed since review.

Pick the perspectives from the diff by `perspectives.md` next to this file; record them and the
reason in the ledger.

Spawn the chosen reviewers:
`afm agent spawn --profile <reviewer profile of the perspective>
--title "<perspective> <unit>" --instruction "<text>"`. The instruction names: the path
of the review contract, the paths of brief.md and delta.md, the review pack path, unit ids and delta requirement IDs,
and in round 2 the previous findings to re-check. Record task_id and message_id
of every helper, register one `reply_to_all` batch (deadline 1800 s), END THE TURN. If spawn is
refused by a quota, run the reviewers in two batches. Then read every
`afm agent helper-result --task-id <id>`; a failed or cancelled reviewer is missing coverage:
spawn it again once.

### Complexity
Before you freeze the worktree for review, run the complexity check from the stage prompt. It compares the tree with
the start of the stage and fails on a new function above the limit, on growth of a function above it, and on
copied code. Files that only a sibling part's ledger names are left to that part. The same check opens the stage's verify, so a problem you leave comes back. It runs on the whole
tree: while another writer is active, treat only this unit's files as final.

For each reported function or copy send its owner a linked request with the report line and this rule:
make the code easier to follow - drop needless branches and cases, return early, reuse what exists, separate
parts that have a meaning of their own. Lowering the number is not the goal: do not cut a function into pieces that
only make sense together. When the problem itself is complex, the owner leaves the code and answers why.

Then spawn one reviewer with the `simplicity` perspective, whatever the diff's size. Its instruction names
the Complexity section of the review contract, `$AFM_STAGE_DIR/complexity/returned.jsonl`, the commit in
`$AFM_STAGE_DIR/complexity/base`, and the owner's reasons. It judges every reported item:
- simpler: done;
- split for the number: the owner puts the pieces back together or finds a real simplification;
- justified: add `{"file", "function", "after", "reason", "reviewer"}` to the array in
  `$AFM_STAGE_DIR/complexity/accepted.json` (`"lines"` instead of `"after"` and an empty function for a copy; values
  from `complexity/report.json`, reviewer is the helper's task id). Only an item the reviewer called justified goes there.
At most 2 such rounds, then ask the user as in step 5. If the check says that complexity was not
measured, that is not a code problem: tell the user.

## 5. Findings
Verify each critical/major finding against the code yourself; drop what has no reachable failing
scenario, merge duplicates by root cause. Send the valid ones to the unit's owner as one linked
request, accept the fix, and re-run ONLY the perspectives that had findings (round 2).
At most 2 review rounds per unit or batch with its writer. What happens to critical/major points
that remain, or to a unit whose writer failed its checks twice, depends on the senior writer:

- there is one: escalate once. Hand it the unit as one request with the remaining findings and
  what the writer tried, record the new owner in the ledger, then re-run the perspectives that
  had findings (round 3). If points remain after that, ask the user; Fix again goes to the
  senior writer;
- none: ask the user.

Ask with `afm stage ask` (options: Fix again, Accept as is, Stop) and follow the answer. Do not
fail the stage on your own.

## 6. Finish
Run the Checks from brief.md once on the combined result of this stage. Write `execution_summary.md`: units
and owners, changed files, check results, review rounds, accepted-as-is findings, the user's answers, functions
returned by the complexity check with the reviewer's judgement. Never write the
final summary while requests or helpers are pending.

End it with a section `## Not verified`: what this change does that nobody has seen working. The last stage shows it
to the user before the merge. It holds
- delta behavior with no test, or tested only against a fake of a database, a queue or another service;
- a check that did not run, with the reason;
- a reported bug that brief.md says could not be run.
One line each: what it is, why, and how to check it by hand. What the tests really ran is verified: do not add general
doubts, load or old problems. When nothing is left, write `none`.
