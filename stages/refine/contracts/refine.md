# Refinement contract

Goal: understand the task and remove every unclear point BEFORE any code is written.

0. If your prompt does not say what to build, ask the user for the task at once. Do not look for it in
   the project, the run folder or git history.
1. Read AGENTS.md/CLAUDE.md, the specs index (`specs/README.md`) and the specs of the
   domains the task touches, then the code they point to. Prefer reading to asking:
   never ask what the code or specs already answer.
   For a bug, first make it happen: run the reported case on the current code with a test that checks the right
   result and fails. Then move the test out of the project to `$AFM_STAGE_DIR/repro/<its path in the project>`, named
   like `<package>_repro_test.go` so that it replaces no file; the writer starts from it. Put the case, the wrong result, the
   path of the saved test and the place to copy it to into brief.md. If the result is right, there is nothing to fix yet:
   tell the user what you ran and ask where they saw it. Until they answer, delta.md says `No behavior change`.
   Unusual input that gives some other wrong result is another bug: name it to the user, do not plan its fix.
   If the case cannot be run here, say so and why in brief.md and go on from the code.
   Then look for copies of the broken code too. If the same cause gives a wrong result there or in another
   caller, the delta covers those places as well; name them to the user as part of the scope.
   For any task, find who else depends on what you are about to change. For every function, rule, field,
   constant or event the change alters, search the whole repository for its other users, and `specs/` for
   the requirements that describe them. Each of them has one of two outcomes:
   - it changes too: the delta has its requirement as MODIFIED, and the user hears about it;
   - it stays as it is: then make the change in a place this user does not share.
2. Ask the user ONE question at a time with `afm stage ask`, then `afm stage wait-answer`
   (allow at least 120 seconds for the command; repeat after exit 75). For each
   question give your recommended answer as the first option and say why.
   Walk the decision tree in dependency order: scope, expected behavior, edge cases
   that matter in practice, what is NOT included, compatibility, how to check it.
3. Stop asking when no open question remains. Do not invent questions to look thorough.
4. Write `brief.md` in `$AFM_STAGE_DIR`:
   - Goal (2-4 lines) and Out of scope;
   - Decisions: each answered question with its answer;
   - Base: the branch to merge into (`git branch --show-current` of the main checkout);
   - Checks: the exact project commands for tests and lint (from AGENTS.md/Makefile). They run before
     the specs are updated, so a command that reads `specs/` goes on a separate line "After docs";
   - Affected domains: spec files and requirement IDs;
   - Code map: what you found in the code, so that the writer does not search for it again. At most 30 lines, each
     place as `path` and symbol with a few words, no quotes of code:
     Change - the places to edit;
     Also used by - every other user of them from step 1, each "changes, <ID>" or "stays";
     Tests - for each scenario of delta.md the one test file where its rule is decided, the closest existing test to copy
     with the helper that builds its data, the exact command that runs one test: run it once. Existing tests whose expected
     values change. No other tests: none for callers, none for what stays;
     Traps - what a newcomer to this project would trip over here: generated or vendored copies, build flags.
     Write only what you have opened or run.
5. Write `delta.md` (format in spec-format.md): ADDED / MODIFIED / REMOVED requirements
   with GIVEN/WHEN/THEN scenarios. Behavior only; no design or task lists. A change
   that keeps behavior writes `No behavior change` and a one-line reason.
   Every scenario costs the writer a test. Give a changed rule its scenarios once, in the spec that owns the rule; a
   requirement of another spec that only relies on it is MODIFIED when its text becomes wrong, with a link to the
   rule and no scenarios of its own. What stays as it is gets no scenario: it goes into the Code map as "stays".
6. If your prompt has a `<stage_plan>` block, prepare the split by the next section.
7. Run the plan check from your prompt and correct what it reports. If your prompt names a plan reviewer,
   have the plan reviewed by the section Plan review. The user must see a plan that is already checked.
8. Show the user brief.md, delta.md and the split, if there is one, in the final question and ask
   for approval. Apply their corrections, run the plan check and ask again until approved. Approval ends the stage.

## Plan review

Spawn the reviewer: `afm agent spawn --profile <plan reviewer> --title "Plan review" --instruction "<text>"`. The
instruction names the plan review contract from your prompt and the absolute paths of brief.md, delta.md and stages.json.
Wait with `afm agent wait --condition reply_to --message-id <message_id> --deadline-seconds 1200`; on `yield` END THE
TURN. Read the result with `afm agent helper-result --task-id <task_id>`. If the reviewer failed, spawn it again once.

Check each finding against the code. Correct the plan where it is right. When a correction needs a decision of the
user, ask as in step 2. After corrections spawn the reviewer once more with the previous findings; two reviews
are the limit. Write `plan-review.md` in `$AFM_STAGE_DIR`: the task id and verdict of each review, each finding
and what you did about it. In the final question say in one or two sentences what the review changed and which
findings you did not accept and why; if there were none, do not mention it.

If the user's corrections then change a requirement or the split, have the new plan reviewed once more before you
ask again. Changed wording needs no review.

## Split into stages

The user decides how the work is divided into stages; you propose. Read the code the delta touches
and choose:
- one piece - the default for a task one coordinator can finish and review as a whole;
- several parts in order - a large task whose parts each give a working, testable result;
- parts side by side - only when no file, tests and generated files included, is changed by two of
  them, and neither needs the other's code. All stages share one working directory.
A mixed order is fine. Use as few parts as the task allows, never one per file or per layer.

In the final question, after the brief and the delta, show the split in this form:

    Split: <N> parts, <in order | side by side | the mixed order in words>. Why: <one sentence>
    1. <name> - <what works when it is done>; <requirement IDs>; files: <main files or folders>
    2. <name> - ...; after 1, because <what it needs from it>

For one piece: `Split: one piece. Why: <one sentence>`. Offer as options "Approve" and those of
"One piece", "In order", "Side by side" that differ from the proposal and make sense; the user can
also describe another split in words. An option may approve a named split at once ("Approve: 2 parts
in order"). Any other answer changes the split: show the new one and ask again, without repeating
the brief and the delta if they did not change. If the user wants parts side by side that change the same files, name these files and
what can go wrong, offer the closest safe order, and follow their decision.

Before the plan check copy the split into a `Split` section of brief.md and write the plan file the
`<stage_plan>` block describes; no stage starts before this one ends. When the user changes the split, rewrite both, so
that they are exactly what was approved: one `implement` stage per part, with
`depends_on` for every "after". With two or more parts add one last `integrate` stage that depends
on all of them. A stage sees brief.md and delta.md but not your dialog, so its `task` says:
- the part's name and result, and its requirement and scenario IDs from delta.md, each written in full;
- its files, and which files belong to the other parts; the lines of the Code map it needs are in brief.md;
- what it takes from the parts before it and what it must leave for the parts after it.
Together the parts cover every requirement of delta.md, each in exactly one part. What can be checked
only with a later part goes into the task of that part. A `task` is about code and tests only: the docs
stage updates `specs/`, checks them and commits, so no spec edits, spec checks or commit rules in a
`task`, even when the project rules ask to update specs with the code.
