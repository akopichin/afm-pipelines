# Review contract

Review the change in the current worktree. Read the approved brief and delta in
the sibling `refine/` stage (`brief.md`, `delta.md`; resolve it from the parent of
`$AFM_STAGE_DIR`) and the project's AGENTS.md. Your request names the unit and its review
pack: baseline commit, changed files, check results and the requirement-to-test map. Review
only that scope with `git diff <baseline> -- <files>` plus `git status` for new files (the final
verify has no pack: the whole change against `<base>` from brief.md). Read changed code
together with its callers, not only the diff.

Read-only: do not edit files, commit, install tools or start the app. Checks the pack
reports as passed are evidence: do not re-run them. Run nothing heavier than a single
targeted test to confirm a suspicion.

## What to report

Report only CRITICAL and MAJOR problems introduced by this change:
- critical: data loss or corruption, crash, security hole, wrong result in the main scenario;
- major: wrong behavior in a supported scenario, broken retained requirement,
  contradiction of the approved delta, race or lost update in normal operation.

Every finding MUST contain all of:
1. `file:line`;
2. a concrete failing scenario - the input or state, the actual result, the expected result;
3. the real caller or path in this repository that reaches it.

A finding without all three is dropped. Do NOT report: style, naming, formatting,
"could be simplified", missing comments, hypothetical races, defensive checks for
impossible input, path aliasing and other exotic corner cases, pre-existing
problems, speculative refactors. When unsure whether it is reachable, leave it out.

## Verdict

- `needs_changes` only if at least one critical/major finding survived the rules above;
- otherwise `pass` with an empty findings list - that is a normal, expected result.

Return everything in ONE final result using the injected AFM result contract.
Put the failing scenario in the finding detail. Do not create a completion marker.
