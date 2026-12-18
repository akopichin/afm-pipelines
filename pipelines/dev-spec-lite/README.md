# dev-spec-lite

Lightweight spec-driven development for small and medium projects: one interactive
refinement, a coordinator with writers, up to five focused reviewers, a final verify and a spec sync.
No frozen helpers, receipts, fingerprints or C4 gates - the project's own test and
lint commands are the checks. Requires AFM 3.1.4+.

```sh
afm pipelines inspect github.com/akopichin/afm-pipelines//pipelines/dev-spec-lite@v2.10.0
afm run --pipeline github.com/akopichin/afm-pipelines//pipelines/dev-spec-lite@v2.10.0 \
  --worktree my-change --idle-timeout 24h
```

Configure Docker autoShim, collaboration and provider credentials in AFM first.
The project keeps its specs in `specs/<domain>/spec.md` (small files, stable IDs,
see [spec format](contracts/spec-format.md)). Requirements are written by the bundled
[writing-specs](skills/writing-specs/SKILL.md) skill: one rule of behaviour per entry, proved by code,
a neighbour's fact linked by its ID.

## Stages

```text
refine      Opus 5.5 medium   Interactive: reads code and specs, asks one question at a time
  |                           (with a recommended answer), writes brief.md + delta.md, the user approves.
  v
implement   Sonnet 5.5 medium Coordinator: splits the delta into units, hands independent ones (disjoint
  |                           files) to two writers (team, TDD for delta behavior only, comments <= 2 lines),
  |                           keeps a ledger. After each unit or batch it writes a review pack (diff scope,
  |                           check results, requirement-to-test map) and spawns one-shot reviewers that
  |                           reuse it (critical/major only, every finding needs a failing scenario):
  |                           correctness and tests on Opus 5.5 medium, spec conformance on Sol 6.2 medium
  |                           always; reliability and simplicity (Opus 5.5 medium) only when the diff
  |                           touches concurrency/I-O/shutdown or adds files, types or ~150+ lines.
  |                           Max 2 rounds per unit, then it asks you instead of failing.
  |  Final verify: Sol 6.2 medium; reads the review packs and checks only code changed after review
  |  (file hashes), the seams between units and uncovered requirements; up to 3 corrections,
  |  stalemate patience 2.
  v
docs        Sonnet 5.5 medium Applies the delta to specs/ by ID, checks the specs (no lost IDs, live
  |                           Evidence and links), runs checks, commits.
  v
merge       Interactive: asks, then merges locally into the base branch. Never pushes.
```

## Roles

Override models with `--pipeline-options` (see the repository's
[role settings](../../docs/model-bindings.md)); a Claude recipe must keep its `auth` block.
Roles: `refiner`, `coordinator`, `writer`, `docs`, `reviewer_correctness`, `reviewer_reliability`,
`reviewer_tests`, `reviewer_simplicity`, `reviewer_spec`, `verifier`.
