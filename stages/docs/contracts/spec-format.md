# Specs and deltas

Specs live in `specs/<domain>/spec.md`, one responsibility per file, indexed in
`specs/README.md`. How to write a requirement, Evidence, Terms, Gaps and how to change a spec
without losing facts is the writing-specs skill: `../skills/writing-specs/SKILL.md`
from the folder of this file.
The project's `specs/README.md` comes first; the skill fills in what it leaves open.

- IDs are stable and never renumbered: `<PFX>-Rnn` requirement, `<PFX>-Snn` scenario
  (GIVEN / WHEN / THEN), `<PFX>-Enn` error, `<PFX>-Gnn` gap. An ID another spec refers to keeps
  its full meaning: a MODIFIED requirement may extend it, not narrow it silently.
- A requirement is one rule of behaviour checked against one place in the code, with its own
  conditions and exceptions; a fact owned by another spec is a link to its ID.
- Every requirement has Evidence: a file path plus a symbol or test name, no line numbers. Name the
  code that decides the rule and the test that checks it. When many files repeat the same call,
  name the shared code and one test, not every file.
- Size limits are the project's; without them 350 lines and 12 000 characters. When a change does
  not fit, split at once: move a coherent group of entries, with their IDs and text unchanged, into
  a subdomain that shares the prefix, and update `specs/README.md`. Never drop requirements and
  never reword entries outside the delta to win characters.
- Check the specs after every change:
  `python3 <skill folder>/check_spec.py specs --repo . --old-git <base>` from the project root,
  where `<skill folder>` is the absolute path of that skill's folder and `<base>` is `git merge-base HEAD <Base branch from brief.md>`: no lost IDs, no broken
  Evidence, no IDs mentioned but defined nowhere.

## delta.md

```markdown
# <change title>

## ADDED
### <domain>/<PFX>-R12 <title>
<requirement text>
#### <PFX>-S20 <scenario title>
- GIVEN ... - WHEN ... - THEN ...

## MODIFIED
### <domain>/<PFX>-R03 <title>
<the complete new requirement text with its existing scenarios; a new scenario only for a rule it owns>

## REMOVED
### <domain>/<PFX>-R07 <title>
Reason: ...
```

Leave unused sections out. A new domain may use only ADDED and creates its spec file.
