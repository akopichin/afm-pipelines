# dev-spec-split

> **Trial.** The package checks whether an approved split helps on large tasks. It may change or be removed.

[dev-spec](../dev-spec/README.md) for large tasks: the planner also proposes how to split the work into stages, and you
approve or change the split together with the plan. See [the split](#the-split). For a task that is one piece of work use
dev-spec: it does the same without the extra stages. Role names start with `dev-spec-split-`, so an options file
written for dev-spec needs them renamed.

[Add to AFM Desktop](afm://library/install?source=https%3A%2F%2Fgithub.com%2Fakopichin%2Fafm-pipelines%2F%2Fpipelines%2Fdev-spec-split%40v2.18.0)

macOS command when viewing on GitHub.

```sh
open 'afm://library/install?source=https%3A%2F%2Fgithub.com%2Fakopichin%2Fafm-pipelines%2F%2Fpipelines%2Fdev-spec-split%40v2.18.0'
```

Requires AFM 4.0.0+. This is a manifest-v2 package; no installation is needed.

```sh
afm pipelines inspect github.com/akopichin/afm-pipelines//pipelines/dev-spec-split@v2.18.0
afm run --pipeline github.com/akopichin/afm-pipelines//pipelines/dev-spec-split@v2.18.0 \
  --worktree my-dev-spec-split --idle-timeout 24h
```

Add `--pipeline-options /absolute/path/options.yaml` for role settings. See
[setup and v1 migration](../../docs/installer.md) and
[roles and approval identities](../../docs/model-bindings.md).
Package files live in the immutable `AFM_PIPELINE_DIR` snapshot; project paths
and worktrees still refer to your application. Configure Docker autoShim,
collaboration, managed browser and provider credentials in AFM first.

The stages plan and approve a project contract, implement using standing writers,
verify independently, exercise real acceptance criteria, update documentation,
commit and optionally merge. Evidence rules are in [project contract](docs/project-contract.md).
C4 approval images and optional visual planning are bundled under `planning/`.
Python 3.9+ and Node 18+ are runtime requirements. Use the YAML presets in
`examples/` to customize full recipes. Existing source, approval and evidence
gates remain mandatory.

## Pipeline at a glance

The diagram shows the default agent assignments.

```text
bootstrap                    Script
  |  Freezes the package tools for this run.
  v
plan                         ОпуПлан (Opus)
  |  Refines the task -> written plan or visual grooming on request -> delta.md.
  |  A reported bug is reproduced first; other users of what changes are listed.
  |  Солянка (Sol) reviews the plan before you see it.
  |  Generates C4 Before/After diagrams for the affected architecture.
  |  Proposes how to split the work into stages.
  |  Shows the plan, C4, split and delta in one approval dialog.
  |  May spawn Архопус (architecture) or ВасЮкс (UX) when needed.
  |  Солянка (Sol) verifies that the approved plan is the reviewed one.
  v
implement                    ЛинусКор (Sonnet), once per approved part, in order
  |  Assigns work to ЛинусБи and/or ЛинусФи (Sonnet).
  |  Preflight -> reviewers of each section chosen by its finished diff -> final Sol verify.
  |  Always correctness, tests and spec; reliability, design and security when the diff
  |  calls for them. The plan's risk sets the minimum.
  |  Preflight failures in the code go back to the writer before review.
  |  With two or more parts a last stage checks them together.
  v
live-run                     ЛинусКор (Sonnet)
  |  Runs the product and records evidence for the approved scenario IDs.
  |  Failure -> writer repair -> independent review -> rerun affected scenarios.
  |  Солянка checks the acceptance evidence.
  v
docs                         Соня (Sonnet)
  |  Applies the accepted delta to specs/ and archives it with the results.
  |  Солянка checks the updated specs and documentation.
  v
commit                       ЛинусКор (Sonnet)
  |  Runs local final checks when selected and commits the code, specs and archive.
  v
merge                        ЛинусКор (Sonnet)
     Checks for conflicting spec changes on the current base.
     For CI final, pushes the candidate branch and verifies GitHub Actions.
     Merges locally after user approval.
```

Planning can record a reason to skip C4 when a diagram adds no value. The
writers and escalation agents are standing roles. Consultations and section
reviews are temporary helpers.

```text
Escalation in implement or live-run

Two rejected candidate rounds or two failed repairs for one task
  |
  v
Астра (GPT-6 Astra) diagnoses -> Опусарх (Opus) repairs
  |
  +-- First rejection after escalation -> user decides whether to try again
  |
  +-- Second rejection after escalation -> Фабула (Fable 5.1) verifies
      the diagnosis -> one bounded repair if warranted -> fresh review
      and acceptance
```

The [escalation skill](skills/afm-dev-escalation/SKILL.md) is the single
definition of escalation evidence, ownership and retry limits; stage prompts,
agents and verify checklists refer to it.

The rules for choosing reviewers come from the shared [implement stage pack](../../stages/README.md),
the same ones dev-spec-lite uses. Everything else in the stage belongs to this package.

## The split

The approval question shows how the plan divides the work: one piece, or several parts in order, and why. Approve
it, pick the other option or describe another split in your own words; the planner shows the new one and asks
again. Nothing is added to the run before you approve, and afterwards the split of that run is fixed.

Each part has its own writers, reviews and checks and leaves the product working. The last stage, always named
`implement`, holds the evidence of the whole change: it is the only part, or the check of all parts together. Parts do not
run side by side, because check receipts cover the shared working tree; writers inside a part still do.

## Specification workflow

Existing behavior belongs under `specs/<domain>/spec.md` in the target
repository. Commit a baseline for affected existing requirements before running
a modifying or removing change. New behavior can seed a domain with ADDED.
Behavior-preserving work includes a short reason in the plan. See
[the delta contract](skills/delta-spec-contract/SKILL.md).

Coordinators check delegated work every five minutes of waiting, even when an
assignment has a one-hour budget. Wait windows are capped at 300 seconds while
the absolute task deadline stays separate. Each wake checks status, results and
recent granted logs/activity. Confirmed failed agents can be replaced before the
task deadline, after proving the previous writer and its modifying commands have
stopped. Silence alone does not establish a hang; missing stop/replacement access
is reported immediately. See [health checks](skills/afm-dev-coordinator/references/health.md).
