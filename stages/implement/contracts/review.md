# Review contract

Review the change in the current worktree. Read the approved `brief.md` and `delta.md`
(your request gives the paths) and the project's AGENTS.md. Your request names the unit and its review
pack: baseline commit, changed files, check results, the requirement-to-test map and file
hashes. Review only that scope with `git diff <baseline> -- <files>` plus `git status` for new
files. Read changed code together with its callers, not only the diff.

`specs/` is updated by the docs stage after implement: untouched specs are not a finding.

Read-only: do not edit files, commit, install tools or start the app. Checks the pack
reports as passed are evidence: do not re-run them. Run nothing heavier than a single
targeted test to confirm a suspicion.

## Load

Only for the reliability perspective. Take the expected load from the README and the deploy config; if they do not
say, name the load you assume. Look for:
- a remote call or query per item where one call could serve all;
- memory that grows without a limit;
- state kept in one process that several replicas must share.
The failing scenario is then the numbers: how many calls, how much memory, which replica gives the wrong answer.
What the real load does not reach is not a finding.

## Sets

When the change adds or treats differently a member of a set - a status, type, flag, event, error - search the repository
for every other place that lists or compares members of that set, unchanged files included. Ask of each what it does
with the new or changed member. A place that now gives a wrong result is a finding of this change.

## Complexity

Only when your request names this section, or in the final verify when `complexity/returned.jsonl` exists in the stage
directory. Each of its lines is one failed check: functions with the complexity before and after, and copied code.
Compare the code at the commit in `complexity/base` with the current code and judge every reported item:

- **simpler** - a reader follows it with less effort: fewer branches and cases, early returns, a duplicate gone, or
  a part moved out that has a meaning of its own: you can say what it does without mentioning the caller;
- **split for the number** - the same logic scattered: helpers with one caller that take many of its locals or change
  its state, names like `part2` or `handleRest`, flags passed to reach a branch, or a jump between functions
  needed to follow one case;
- **justified** - the code is unchanged, the problem itself is complex, and splitting would only scatter it.

Return a judgement with one sentence of evidence for each item. "Split for the number" and an unconvincing reason
are MAJOR findings here: `file:line` and what a reader now has to do are enough, no failing scenario is needed.
Do not ask for more than the reported items, and do not demand a lower number when the code is clear.

## Final verify

The units were already reviewed; do not repeat that work. Read `review/*.md` and
`execution_summary.md` in `$AFM_STAGE_DIR`. Your scope is the whole change against `<base>`
from brief.md, narrowed to:
- files whose `sha256sum` differs from the hashes in their pack, and changed files in no pack:
  review them in full;
- the seams between units: calls and shared data across files of different units;
- delta requirements that no unit covered;
- the Complexity section above, when it applies: every entry of `complexity/accepted.json` was called justified by the
  reviewer whose task id it names, and the fixes made the code simpler, not just scattered.

If the stage did one part of the delta (the Split section of brief.md lists several), the scope is that part: its
requirement IDs, and the files named in its packs and `execution_summary.md`. Changed files of
other parts, their requirements and a check that fails only because of them are not findings.

If every hash matches and there is one unit, confirm that and the Checks result and stop.
Without review packs, review the whole change.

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
"could be simplified" (outside the Complexity section), missing comments, hypothetical races, defensive checks for
impossible input, path aliasing and other exotic corner cases, pre-existing
problems, speculative refactors. When unsure whether it is reachable, leave it out.

## Verdict

- `needs_changes` only if at least one critical/major finding survived the rules above;
- otherwise `pass` with an empty findings list - that is a normal, expected result.

Return everything in ONE final result using the injected AFM result contract.
Put the failing scenario in the finding detail. Do not create a completion marker.
