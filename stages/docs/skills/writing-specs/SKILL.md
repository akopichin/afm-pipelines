---
name: writing-specs
description: Use when writing, rewriting or reviewing behaviour specifications in a specs/ directory (spec.md files with requirement IDs, Evidence, Gaps, Scenarios), or when a spec is hard to verify against the code, repeats neighbouring specs, or exceeds its size limit.
---

# Writing specs

A spec tells a reader what the code does now, so that they can check it against the code and check
a change against it. A good spec reads as a short, connected account of one area: its parameters,
its rules, the consequences that would surprise a reader, and where proof is missing.

Project rules come first. Read `specs/README.md` of the repository: prefixes, ID ranges, section
names and their language, size limits, baseline commit. This skill covers what such a README
leaves open; a project without one starts from [readme-template.md](readme-template.md).

## A requirement

A requirement is one rule of behaviour that a reader checks against one place in the code (one
function, one block) or one test. The rule keeps its own conditions and exceptions:

```
- **WORK-R14.** Таймаут элемента начинается после получения слота: 3m у price и moderation, 5m у image; ожидание слота в него не входит.
  Evidence: `internal/services/worker/price_checker.go` — `PriceChecker.processBatch`; …
```

Split an entry only when its parts are checked in different places of the code, or when a part
belongs to another spec. Do not split one rule into its clauses: a reader then jumps between IDs to
rebuild what one block of code does.

Write it so it can be checked:

- name the acting component or symbol; no "система", no passive voice;
- put the condition first;
- give numbers with units, and the constant in the Terms table;
- say what a caller, the database, a metric, a queue or another component can observe, including
  the order of two observable effects.

Leave out what nobody outside can observe: log lines, stopping a ticker, struct fields, which
helper is constructed inside.

Evidence names the file from the repository root, in full and without abbreviations, and the
symbol or test that proves the rule, no line numbers. When the rule speaks of several symbols ("каждый job-воркер"), Evidence lists each of
them. A number in the rule is proved by its constant: list the constant next to the function. A
test is evidence only if it calls the code the rule is about.

## The parts of a spec

Use the section names of the project README, in its language; subsection headings follow the same
language rule.

- **Scope** — what this spec owns, and links to the neighbours that own the rest (spec + ID).
- **Terms** — the domain words, one word per concept, used exactly so in the requirements. Code
  identifiers stay in backticks as in the code. When the area has parameters (timeouts, sizes,
  intervals, per-mode values), give them as one table with the constant names: readers come back
  to it more than to anything else.
- **Requirements** — grouped by subsection when the area has several stages (construction, loop,
  batch, deadlines).
- **Errors**, **Scenarios** (GIVEN / WHEN / THEN, each ends with the IDs it illustrates).
- **Gaps** — behaviour nothing proves, and where code, tests and docs disagree, with the project's
  tags. A statement without evidence goes here, not to Requirements. A gap about tests ("no test
  covers X") is checked like a requirement: open each test you name and say what it does call.

State the consequences a reader would not guess from the names: ticks lost when a pass runs long,
a batch processed although its fetch deadline passed, a deadline that does not stop an uncooperative
handler. These are what readers and reviewers need most. Say each once: a scenario illustrates a
rule, it does not restate it. A consequence that holds only because of a neighbour's values
(another spec's batch sizes, timeouts, flags) is not this spec's rule: link the neighbour in a
scenario instead.

Size: aim at the project's target size, not at its hard limit. A rewrite should come out about as
long as the original; if it grows by more than a sixth, look for statements made twice, details
nobody outside can observe and restated neighbours before anything else.

## Each fact in one spec

Before writing a fact, search the other specs for it (`grep -rn '<symbol or number>' specs/`). If
another spec owns it, link that spec and ID instead of restating it. If you find a duplicate in
your own spec, keep the owner's version and replace yours with the link.

## Rewriting an existing spec

1. List the facts of every entry of the old spec before writing, as a table `| old ID | fact | where now |`;
   fill the last column as you write. Save it where the caller asks (a pipeline names the file): a reviewer
   checks the new text against it.
2. For every ID, find who refers to it: `grep -rn 'PFX-R12\b' specs/ docs/`. An ID others refer to
   keeps its full meaning; do not narrow it. An ID may move to another spec only together with its
   meaning, and the referrers are updated or listed for update.
3. Do not delete a published ID silently. If its fact belongs to another spec, follow the project
   README's rule for moved IDs; when it has none, name the moved IDs and their new owner in one
   line of Scope ("WORK-R05–R07 перенесены в BOOT-R11–R14") instead of keeping empty entries.
4. Write the new text. Keep the wording of a fact unless its entry is split, merged or moved: a paraphrase is
   where conditions and consequences change unnoticed ("shifts the next poll" for "the next pass starts at
   once"). A fact you split off gets an ID from the free part of the spec's range
   (`grep -rhoE '\*\*PFX-[RSEG][0-9]+' specs/ | sort -u`); a range that is full gets a new range,
   noted in the README map.
5. Check every fact of step 1 against the new text: each is present once, with its conditions,
   numbers and words like "только", "не", "после" intact. A fact you leave out on purpose (nobody
   outside can observe it) is listed in your report with the reason; it never disappears silently. Check every new statement against the
   code; one you cannot prove goes to Gaps.
6. Run `python3 <this skill's folder>/check_spec.py <new spec or dir> --repo <repo root> --old-git
   <base commit>` (or `--old <file or dir>` for a copy): lost IDs (an ID named in a Scope line as
   moved counts as kept), Evidence that points nowhere, IDs mentioned but defined nowhere, size in
   characters and growth against the original, narrowed IDs others refer to. Pass the project's
   limits with `--max-lines` and `--max-chars` when they differ from 350 and 12000.
7. For review, `python3 <this skill's folder>/review_pack.py --repo <root> --old-git <base> --out <dir>`
   writes per changed spec the changed entries old and new side by side, the new and removed entries, and
   every reference the change added with the text of its target; `--dups` adds names that the text of
   several specs repeats. A reviewer reads these instead of whole specs.
8. Over the size limit, first remove duplicates of neighbours and implementation details; then
   split off a coherent subdomain with its own ID range. Never drop a fact to fit.

## Writing specs for a project that has none

1. Map the code into domains before writing any spec: one responsibility per spec, every package
   either owned by a domain or listed as out of scope with a reason. Give each domain a prefix and
   each spec of a prefix its own ID range. Write the map, the rules and the dependency graph into
   `specs/README.md` from [readme-template.md](readme-template.md).
2. Write each spec from the code, smallest dependencies first, so later specs can link earlier
   ones instead of restating them. Every requirement gets Evidence; anything you cannot prove goes
   to Gaps.
3. Check the whole set: `check_spec.py specs --repo .` reports sizes, broken Evidence and IDs
   mentioned but defined nowhere. `review_pack.py --repo . --old-git <commit before the specs> --out <dir>
   --dups` lists every reference with its target and the names several specs repeat. Then read the specs
   side by side for the same fact in two places and for the same concept under two words.

## Red flags

- An area's behaviour spread over many IDs that a reader must collect → merge the clauses of one
  rule.
- A requirement that restates a neighbour spec → link its ID.
- An ID referenced elsewhere whose text got shorter → you narrowed it.
- Evidence that names one of three symbols the rule covers → list all three.
- A rewrite with fewer facts than the original → go back to step 5.
- A rewrite much longer than the original, or right at the size limit → cut repeats first.
