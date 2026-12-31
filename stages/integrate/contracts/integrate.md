# Checking the parts together

The delta was implemented by several stages in one worktree. Each part has already been reviewed; do not
repeat that. Look only at what no single part could see. The parts are listed in the Split section
of brief.md; their `execution_summary.md` and `review/*.md` are in the sibling stage directories.

1. Read brief.md, delta.md and the summaries of the parts, then the whole change against
   `git merge-base HEAD <Base branch from brief.md>`, uncommitted and new files included.
2. Check:
   - calls and data that cross from one part to another: signatures, formats, defaults, errors, order;
   - requirements of delta.md that no part implemented or tested, or that two parts did differently;
   - the same helper or type added by two parts;
   - problems the parts recorded but left alone;
   - files changed by two parts: neither change was lost.
3. Run the Checks from brief.md on the whole tree.
4. Fix what you can show to be broken, with a failing test first when behavior changes. Keep the
   fixes small; no redesign and no work beyond the delta. If the parts contradict each other and
   delta.md does not settle it, ask the user with `afm stage ask`.
5. Do not touch `specs/`, commit or push: the docs stage does it. Write `execution_summary.md`:
   what was checked, what was fixed and where, the check results. End it with a section `## Not verified`: the lines of
   that section from every part, without those you have now seen working, or `none`.

## Verify

Read-only. Your scope is the list in step 2 and the fixes named in `execution_summary.md`. Untouched
`specs/` are not a finding. Report only critical (data loss, crash, security hole, wrong result in the
main scenario) and major (wrong behavior in a supported scenario, a requirement of the delta missing or
contradicted) problems, each with `file:line`, a concrete failing scenario and the real caller that
reaches it. Drop a finding without all three. No style, exotic cases or problems older than this
change. `pass` with no findings is a normal result.
