# Refinement contract

Goal: understand the task and remove every unclear point BEFORE any code is written.

1. Read AGENTS.md/CLAUDE.md, the specs index (`specs/README.md`) and the specs of the
   domains the task touches, then the code they point to. Prefer reading to asking:
   never ask what the code or specs already answer.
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
   - Checks: the exact project commands for tests and lint (from AGENTS.md/Makefile);
   - Affected domains: spec files and requirement IDs.
5. Write `delta.md` (format in spec-format.md): ADDED / MODIFIED / REMOVED requirements
   with GIVEN/WHEN/THEN scenarios. Behavior only; no design or task lists. A change
   that keeps behavior writes `No behavior change` and a one-line reason.
6. Show the user brief.md and delta.md in the final question and ask for approval.
   Apply their corrections and ask again until approved. Approval ends the stage.
