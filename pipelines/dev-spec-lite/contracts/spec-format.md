# Specs and deltas

Specs live in `specs/<domain>/spec.md`, one responsibility per file, indexed in
`specs/README.md`. A spec follows the project's existing format; if the project has
none, use: Scope - Terms - Requirements - Errors - Gaps.

- IDs are stable and never renumbered: `<PFX>-Rnn` requirement, `<PFX>-Snn` scenario
  (GIVEN / WHEN / THEN), `<PFX>-Enn` error, `<PFX>-Gnn` gap.
- Every requirement has Evidence: a file path plus a symbol or test name, no line numbers.
- A spec file stays under 350 lines / 12 KB. On overflow split it into subdomains that
  share the prefix; never drop requirements to fit. Update `specs/README.md`.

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
<the complete new requirement text with all its scenarios>

## REMOVED
### <domain>/<PFX>-R07 <title>
Reason: ...
```

Leave unused sections out. A new domain may use only ADDED and creates its spec file.
