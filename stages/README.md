# Shared stages

[Stage packs](https://github.com/akopichin/afm/blob/main/docs/stage-packs.md): one stage each, with its prompt,
contracts, skills and verify steps. A flow plugs a pack in with `use` and keeps for itself the order of stages,
the models, the roles and the team. Requires AFM 3.5.0+; adding `implement` stages by an approved split
requires AFM 4.0.0+.

| Pack | What the stage does | Used by |
| --- | --- | --- |
| `refine` | Reads code and specs, asks the user one question at a time, writes `brief.md` and `delta.md`, gets approval. A reported bug is reproduced first with a test that the writer then starts from; if it does not happen, no fix is planned. `brief.md` has a map of the code for the writers. In a flow with planned stages also agrees on the split of the work; the plan is checked by a script and, if you name a `plan_reviewer`, by another model before the user sees it | dev-spec-lite |
| `implement` | A coordinator with writers; reviewers are chosen by each unit's diff; a [check](#complexity-check) that the code did not get harder to read; a final read-only verify; the summary lists what was not verified | dev-spec-lite; dev-spec and dev-spec-split take the choice of reviewers |
| `integrate` | Checks two or more finished parts together: calls and data between them, uncovered requirements, the project's checks; fixes what is broken | dev-spec-lite |
| `docs` | Applies the delta to `specs/` by requirement ID, checks the specs, commits code and specs together | dev-spec-lite |
| `merge` | Shows what a reviewer never accepted and what was not verified, asks the user, then merges into the local base branch; never pushes | dev-spec-lite |

## Use a pack

```yaml
stages:
  - use:
      git: https://github.com/akopichin/afm-pipelines.git
      ref: stages-v1.5.1
      path: stages/refine
    id: refine
    command: my-refiner

  - use:
      git: https://github.com/akopichin/afm-pipelines.git
      ref: stages-v1.5.1
      path: stages/implement
    id: implement
    depends_on: [refine]
    command: my-coordinator
    with:
      writers: writer-a, writer-b
      reviewer_profile_prefix: my-reviewer-
      verifier: my-verifier
```

`command` selects the agent of the stage; without it the stage runs on the project's default agent. Any other
[stage field](https://github.com/akopichin/afm/blob/main/docs/flow-reference.md#stage-fields) next to `use`
replaces the pack's field as a whole. Print the result with `afm validate --show-resolved flow.yaml`.

`refine`, `docs` and `merge` can be used on their own. `docs` and `implement` need a `brief.md` and a `delta.md`
in the directory of an earlier stage, `refine` unless you name another one.

## Parameters

| Pack | Parameter | Default | Meaning |
| --- | --- | --- | --- |
| `implement`, `integrate`, `docs` | `brief_stage` | `refine` | Id of the stage that wrote `brief.md` and `delta.md` |
| `refine` | `plan_reviewer` | `none` | Collaboration profile that reviews the plan before the user approves it |
| `implement` | `writers` | `writer-a, writer-b` | Team ids of the writers, as text |
| `implement` | `senior_writer` | `none` | Team id of a stronger writer. A unit goes to it once after two rejected review rounds. With `none` the user decides at that point |
| `implement` | `reviewer_profile_prefix` | `implement-reviewer-` | Beginning of the reviewers' profile names, see below |
| `implement` | `complexity_limit` | `15` | Limit of the [complexity check](#complexity-check); `0` turns it off |
| `implement`, `integrate` | `verifier` | `claude` | Command of the final verify agent |
| `implement`, `integrate` | `max_failures` | `3` | Corrections allowed by the final verify |
| `merge` | `base_branch` | the Base branch from `refine/brief.md` | Branch to merge into |

`implement` needs `collaboration.mode: assistants`, the writers in the flow's `team`, and a
collaboration profile per review perspective, named prefix + perspective: `correctness`, `tests`, `spec`,
`reliability`, `simplicity`, `security`. The first three review every unit; the rest join when the diff calls for
them. The rules are in [perspectives.md](implement/contracts/perspectives.md).

## Complexity check

`implement` compares the code with what it was when the stage started and returns the work when

- a new function has cognitive complexity above the limit;
- a function above the limit grew by 3 or more;
- 15 or more lines of code were copied.

Old problems do not count, and neither do tests, generated files and bundles. It works for the languages of
[lizard](https://github.com/terryyin/lizard), Go, TypeScript, Python, Java and others; copies are found by
[jscpd](https://github.com/kucherenko/jscpd). The writer simplifies the code or explains why it has to be complex,
and the `simplicity` reviewer judges it: simpler, split only for the number, or justified. The
final verify checks that judgement again. Needs `uv` and `npm`; the first start downloads both tools. Results are in the
stage directory under `complexity/`.

## Split the work with the user

With [planned stages](https://github.com/akopichin/afm/blob/main/docs/planned-stages.md) `refine` proposes how to
divide the work, in order or side by side, and adds the stages the user approved. It does so when an insertion
point reads its plan file; otherwise it only writes the brief and the delta.

Before the user sees the plan and again before the stage ends, a script returns it to the agent when

- there is no `implement` stage, a part has no task, a requirement is in no task, or two or more parts are not followed
  by one `integrate` stage that waits for all of them;
- `delta.md` mentions a requirement that exists nowhere, changes one that no spec has, or adds one that already exists;
- a scenario checks again a rule that another requirement already covers, or tests are planned for code that only uses
  such a rule;
- a `plan_reviewer` is set and no reviewer has worked in this run.

```yaml
templates:
  implement: { use: ..., command: my-coordinator, with: ... }   # the names implement and integrate are fixed
  integrate: { use: ..., command: my-coordinator, with: { verifier: my-verifier } }

stages:
  - { use: ..., id: refine, command: my-refiner }
  - { id: build, depends_on: [refine], stages_from: refine/stages.json, max_stages: 8 }
  - { use: ..., id: docs, depends_on: [build] }
```

[dev-spec-lite](../pipelines/dev-spec-lite/flow.yaml) is a complete example. Its
[agents.yaml](../pipelines/dev-spec-lite/agents.yaml) has the recipes and profiles.

## Change a pack

1. A pack sees only its own folder. `spec-format.md` and the `writing-specs` skill are needed by `refine` and
   `docs`, so `docs` holds copies: edit them in `refine` and run `stages/sync-copies.sh`.
2. Raise `version` in the pack's `stage.yaml`.
3. Set the new tag in `ref` of the flows that use the packs and in `tests/packages.test.mjs`, then run `npm test`.
   The tests take the packs from the checkout, so the tag does not have to exist yet.
4. Publish both tags: `stages-v…` for the packs and `v2.…` for the pipelines. A published tag never moves. Runs
   that are already going keep the snapshot they started with.
