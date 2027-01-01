# dev-spec-lite

Lightweight spec-driven development for small and medium projects: one interactive
refinement, a coordinator with writers, up to six focused reviewers, a final verify and a spec sync.
No frozen helpers, receipts, fingerprints or C4 gates - the project's own test and
lint commands are the checks. Requires AFM 4.0.0+.

```sh
afm pipelines inspect github.com/akopichin/afm-pipelines//pipelines/dev-spec-lite@v2.16.0
afm run --pipeline github.com/akopichin/afm-pipelines//pipelines/dev-spec-lite@v2.16.0 \
  --worktree my-change --idle-timeout 24h
```

Configure Docker autoShim, collaboration and provider credentials in AFM first.
The project keeps its specs in `specs/<domain>/spec.md` (small files, stable IDs,
see [spec format](../../stages/refine/contracts/spec-format.md)). Requirements are written by the bundled
[writing-specs](../../stages/refine/skills/writing-specs/SKILL.md) skill: one rule of behaviour per entry, proved by code,
a neighbour's fact linked by its ID.

## Stages

```text
refine      Opus 5.6 medium   Interactive: reads code and specs, asks one question at a time
  |                           (with a recommended answer), writes brief.md + delta.md, proposes how to split the work into
  |                           stages; the user approves or changes both. A reported bug is reproduced first: if the
  |                           case works, refine asks where you saw it instead of planning a fix.
  |                           It looks for everything else that uses the changed code, and writes a map
  |                           of the places for the writers into brief.md.
  v
implement   Sonnet 5.5 medium Coordinator: splits the delta into units, hands independent ones (disjoint
  |                           files) to two writers (team, TDD for delta behavior only, comments <= 2 lines),
  |                           keeps a ledger. After each unit or batch it writes a review pack (diff scope,
  |                           check results, requirement-to-test map) and spawns one-shot reviewers that
  |                           reuse it (critical/major only, every finding needs a failing scenario):
  |                           correctness and tests on Opus 5.6 medium, spec conformance on Sol 6.2 medium
  |                           always; reliability, simplicity and security (Opus 5.6 medium) only when
  |                           the diff touches concurrency/I-O/shutdown, adds files, types or ~150+ lines,
  |                           or touches access rights, secrets, outside input or commands.
  |                           Max 2 rounds per unit, then it asks you instead of failing.
  |                           A writer stops after three failed attempts at one obstacle and says so;
  |                           when one goes round in circles, the coordinator asks you to restart it.
  |                           If the change makes functions too complex or copies code, the writer
  |                           simplifies it and the simplicity reviewer checks that it became clearer,
  |                           not just cut into pieces (see Complexity check in stages/README.md).
  |                           One such stage per approved part, in the approved order.
  |  Final verify: Sol 6.2 medium; reads the review packs and checks only code changed after review
  |  (file hashes), the seams between units and uncovered requirements; up to 3 corrections,
  |  stalemate patience 2.
  v
integrate   Sonnet 5.5 medium Only with two or more parts: checks calls and data between them, uncovered
  |                           requirements and the project's checks, fixes what is broken; Sol 6.2 verifies.
  v
docs        Sonnet 5.5 medium Applies the delta to specs/ by ID, checks the specs (no lost IDs, live
  |                           Evidence and links), runs checks, commits.
  v
merge       Interactive: shows what a reviewer never accepted and what nobody has seen working (tested only
                              against a fake, or a check that did not run), asks, then merges locally into
                              the base branch. Never pushes.
```

The stages are shared [stage packs](../../stages/README.md); this package adds the order, the models, the roles
and the team. AFM fetches the packs from GitHub by tag when a run starts.

## The split

Refinement ends with one question that shows the brief, the delta and the proposed split:

```text
Split: 2 parts, in order. Why: the API needs the new storage format.
1. Storage - notes keep tags; NOTE-R04, NOTE-R05; files: notes/store.py
2. API and CLI - create and filter by tag; NOTE-R06; files: notes/api.py, notes/cli.py; after 1,
   because it calls the new storage methods
```

Approve it, pick "One piece", "In order" or "Side by side", or describe another split in your own words. The agent
shows the new split and asks again; nothing is added to the run before you approve.

- A small task is proposed as one piece and runs as one `implement` stage.
- Parts share one working directory, so side by side fits only parts that change different files. The agent
  names the shared files if you ask for it anyway. The two writers are shared by all parts too.
- After approval the split of this run is fixed; you can still add a stage by hand.
- A script compares the written plan with the delta before any code is written: every requirement is in a task,
  and two or more parts end with one `integrate` stage that waits for all of them.

## Roles

Override models with `--pipeline-options` (see the repository's
[role settings](../../docs/model-bindings.md)); a Claude recipe must keep its `auth` block.
Roles: `refiner`, `coordinator`, `writer`, `docs`, `reviewer_correctness`, `reviewer_reliability`,
`reviewer_tests`, `reviewer_simplicity`, `reviewer_security`, `reviewer_spec`, `verifier`.
