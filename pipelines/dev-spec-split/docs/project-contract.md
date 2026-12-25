# Development project contract

The plan stage writes `dev-plan.md` and `project.json` under its absolute stage
path. New plans use `schema_version: 2`. Frozen helpers for existing runs retain
their old contract; the new helper also reads version 1 without the new gates.
Keep requirements and decisions in the plan and reference shared skill protocols.

## Architecture images for approval

Ordinary planning generates `c4.json`, `c4-manifest.json`, `c4-approval.md` and
revisioned PNGs under `artifacts/`. Focused Before/After views use real source
references and plan task IDs. The primary After view is inline in the existing
approval question; a compact table links all Before/After images. C2 describes
containers, C3 components and C4 meaningful code detail. An explicit `skip_reason`
is permitted when no architecture view would help explain the change.

The frozen [C4 helper](../planning/C4.md) binds the source, plan/project bytes,
model, image hashes and actual AFM question. It does not approve implementation;
`approval.md` and the independent plan review still check the real human answer.
Keep generated links separate from the hashed `dev-plan.md`. A changed proposal
needs fresh images and question binding, preserving the earlier artifacts.

## Optional grooming artifacts

Ordinary planning does not require workshop artifacts or a planning-mode question.
The workshop is available only on explicit user request or when resuming an
existing visual session; do not offer it during ordinary planning. Saved mode
choices retain their original dialog evidence. Existing workshop artifacts always
require the complete visual approval gate.

When using the workshop, the plan stage additionally keeps a source-grounded
`grooming.json`, a durable `grooming-checkpoint.json`, a sealed
`grooming-approval.json` and a standalone
`report.html`. These do not change the `project.json` schema. Every plan section,
task, visual step and technical detail must state What changes and Why.
Function/contract details describe Before/After, references and preserved
invariants; planned checks describe the expected observation without claiming PASS.

Comments can address the whole plan, a step or a specific element. They and the
agent's replies remain attached to their original targets. Browser storage helps
within the session; saved checkpoints recover discussion and drafts after restart.
The page's readiness action only hands off to the one existing AFM approval
dialog. Its seal binds the displayed revision, exact plan/project bytes, saved
discussion, source identity and original human answer. Automatic answers do not
satisfy the gate. See the frozen [workshop protocol](../planning/README.md).

Architectural grooming applies to backend and documentation tasks as well; it
does not by itself select UI acceptance, load the UI skill, or add product theme
sweeps. Source identity for the visual baseline covers tracked/nonignored files;
the execution contract still declares ignored inputs and acceptance scope.

## Split

`split` divides the implementation into stages. The user approves it together with the plan:

```json
"split": {
  "reason": "The API needs the new storage format",
  "parts": [
    {"id": "storage", "name": "Storage", "sections": ["S1"], "task": "Result, files, what it leaves for the next part"},
    {"id": "api", "name": "API and CLI", "sections": ["S2", "S3"], "task": "..."}
  ]
}
```

- One part is one piece of work and becomes the stage `implement`. Two or more run in the listed order as
  `implement-<id>`; then `implement` checks them together. At most 8 parts.
- Every section of `review.sections` belongs to exactly one part. A part does not cut a section.
- Each part leaves the product working: the `preflight` and `implement` checks run after every part and must
  pass there. Merge parts, or choose other checks, when they cannot.
- `task` says what works when the part is done, its scenario IDs, its files, what it takes from earlier parts and
  leaves for later ones. A stage does not see your dialog. Leave out commit rules.
- After approval `helper split-plan` writes `stages.json`; `split-plan --check` compares it with the contract.
  After the stages are added the split of the run is fixed.

## Execution and evidence

Required fields: `base_branch`, `environment_id`, `input_paths`, `checks`, `live`,
`acceptance` and `review`. Review selection, role mappings, escalation profiles
and budgets retain their existing flow-defined format.
`review.escalation_profiles.repeated_failure` names the installed profile of the
standing `rescue-architect` (`dev-spec-split-escalation-architect`) and
`review.escalation_profiles.findings_verifier` the profile of `fabula`
(`dev-spec-split-escalation-verifier`). Thresholds, counters and handoff records are
defined only in the [escalation skill](../skills/afm-dev-escalation/SKILL.md).
Wait windows and recovery of failed agents follow the coordinator's
[health checks](../skills/afm-dev-coordinator/references/health.md).

- `environment_id` identifies the actual toolchain/dependency environment. A
  receipt may be reused only after confirming the environment is unchanged.
- Top-level `input_paths` includes relevant ignored inputs; all tracked and
  nonignored untracked files are included by default. Run artifacts are excluded.
- `checks` has `implement`, `docs` and `final` groups. Local groups have `commands`, an
  array of `{argv, cwd?, timeout?, input_paths?}`. Empty commands require `skip_reason`. Commands
  use argument arrays; shell pipelines explicitly use `bash -o pipefail -c`.
- For final verification choose exactly one source in the approved plan.
  Omitted `source` means `local`. To use GitHub Actions instead of local final
  commands, set `checks.final` as below, filling in the project's actual values.

  ```json
  {
    "source": "github-actions",
    "repository": "OWNER/REPO",
    "workflow": "checks.yml",
    "branch": "feature/candidate",
    "required_jobs": ["Build", "Test (linux)"]
  }
  ```

  Use a candidate branch distinct from the base and the exact displayed job
  names, including matrix variants. Verify that this workflow runs on branch
  push and covers the required commands, dependencies and ignored inputs in CI.
  The committing environment needs Git push access to the approved repository
  and authenticated `gh api` with Actions read access on github.com.
  Keep local failures and logs. Changing the final source requires plan approval.
  After publishing the committed candidate, run
  `helper checks --group final --stage merge --wait 1800`.
  The latest push run and each required job in its latest attempt must complete
  successfully. The helper records links, SHA and attempt in
  `merge/checks-final-ci.json`. Run `helper receipt --group final --stage merge`
  before integration to recheck that evidence against the API.
- A group's optional `prepare` array uses the same command format for generators,
  formatters or builds that rewrite outputs. Run `helper prepare --group GROUP
  --stage STAGE`, inspect changes and freeze/review the generated candidate before
  checks. Preparation has its own receipt and is not a passed test. The checks
  gate requires current preparation when declared; unexpected check-generated
  changes still invalidate the result. Preserve required build/test commands.
- Optional `input_paths` on an implement/docs command or group, `live`, or a criterion scopes
  its fingerprint to project-relative files/directories. Top-level ignored inputs
  remain included. The selection must cover the complete dependency closure,
  including config, templates, shared code and build inputs. Review its rationale;
  omit it when uncertain. No parent traversal or empty scopes. Final checks always
  fingerprint the whole tree. File deletion, new files in selected directories,
  contract changes and environment changes invalidate matching evidence.
  A command scope overrides its group scope and must remain within the group's
  dependency coverage. Prefer separate command scopes for independent backend/UI
  checks; do not narrow scopes to hide a failed check.
- `live` has `required` and `reason`; optional `input_paths` identifies all product
  inputs. A docs-only/non-executable change can set required false with no live
  criteria. Required project tests/builds still run.

`helper identity` prints the whole source identity. `identity --live` uses the
live product scope; `identity --criterion ID` uses that criterion's input scope,
falling back to live scope and then the whole tree. Copy the actual returned
`tree`, `contract_sha256`, `environment_id`; HEAD alone is insufficient.
`identity --criteria` returns an ID-to-identity map for all criteria in one operation.
It and `live-gate` hash each distinct scope once, then recheck stability before
returning. This cache lives only for that invocation; subsequent invocations read
current content, including uncommitted edits. Branch names are not cache keys.

Checks retain each attempt's command logs and archive replaced receipts. The
helper does not prove that a chosen input scope is complete or an observation is
truthful: independent review remains responsible for those semantic checks.

Implement/docs checks reuse individual successful command results automatically
within the same run, stage and group. The key includes the complete declared input
content, command specification (including timeout and working directory), contract
hash and environment identity. Original logs must still exist. Commands that failed
or changed their inputs are not cached; successful prefixes survive a later command's
failure. The group still checks input stability before accepting its new receipt.
Final checks do not use this per-command cache; explicit reuse of a complete matching
final receipt remains available. Confirm the toolchain/environment before reuse.
Use `checks --fresh` only for an explicitly budgeted diagnostic rerun: it bypasses
both command caching and `--reuse`, preserving the earlier logs.

## Acceptance routing

Select by changed observable behavior, not source language or repository stack.
Mixed tasks combine interfaces. A backend change can require a UI journey; an
interaction fix does not automatically require prototype/theme sweeps.

```json
{
  "interfaces": ["api"],
  "reason": "Only the command API changes",
  "ui": {"mode": "none", "reason": "No UI behavior changes"},
  "criteria": [{
    "id": "L1", "requirement": "R1", "interface": "api",
    "action": "Send the same command twice concurrently",
    "expected": "Exactly one job starts",
    "evidence_kind": "network"
  }]
}
```

Place this object in `acceptance`. With a spec delta, a criterion that exercises
a delta scenario sets `scenario` to its ID and `requirement` to that scenario's
requirement ID. A criterion without `scenario` guards retained behavior outside
the delta. Interfaces: `api`, `cli`, `library`, `ui`,
`docs`. Set UI mode to `none`, `behavior`, `visual` or `prototype`, with a reason.
For non-none modes also list concrete `surfaces`, such as `People drawer at 390`
and `wide People panel after toggle`. Prototype mode includes approved `references`
paths. Declare any ignored reference inputs in the top-level input fingerprint or
preserve immutable reference copies/hashes for review.

Only participants assigned UI work read `afm-ui-acceptance`. Backend-only work
requires neither UI previews nor visual reviewers. Select UX/design helpers for
actual uncertainty or visual risk, not as standing participants. The UI skill
bounds widths/themes/states to the affected behavior and specifies early previews.
`ui-gate` requires `implement/ui-preview.json` for selected UI surfaces before
implementation completes; it is a no-op for backend-only work.

Each live criterion has a unique stable `id`, `requirement`, selected `interface`,
`action`, `expected`, and `evidence_kind`: `observation`, `network`, `screenshot` or
`measurement`. Use atomic criteria: separately required dimensions/actions need
separate IDs. Specifying network evidence means the actual response/status must
be captured; opening a dialog is not submitting it. A baseline bug violating an
explicit criterion is still blocking. Non-executable tasks use an empty list.

## Structured live result

`live-run/result.json` includes the identity from `identity --live`, `verdict`,
`decision`, `reason`, overall `evidence`, `criteria`, `repairs` and `pending_work`.
Each criterion appears exactly once, with its own `identity --criterion ID` and:

```json
{
  "id": "L1", "status": "PASS",
  "observed": "Both responses were captured; only one job was created",
  "evidence_kind": "network", "evidence": ["round1/L1-network.json"]
}
```

Evidence paths may be relative to the stage or absolute. Every referenced file
must exist. Actual observations and matching identity are required per criterion;
changing only the overall result identity cannot refresh older observations.
Unchanged criterion input identities allow reuse of actual observations. Unknown
impact requires repeating the full scenario. Unit tests cannot replace required
live observations. AI verify checks content, fidelity and declared scope.

`repairs` is empty when no repairs occurred. Otherwise each entry has `id`, the
underlying `invariant`, `status: accepted`, and nonempty `review_evidence` and
`regression_evidence` file lists. Use the coordination ledger for repair counts,
request/result IDs and dispositions. `pending_work` must be an empty list before
completion; unfinished repairs/reviews cannot be hidden by a report.

- `PASS` with `decision: continue` requires all criteria to pass.
- A scoped user exception uses criterion `status: WAIVED`, `reason` and
  `authorization_file` pointing to the original user instruction. Preserve the
  observation/evidence and affected criterion ID. Overall verdict must be
  `ACCEPTED_WITH_EXCEPTIONS`, decision continue. Verify checks the actual user
  authorization and scope; arbitrary files do not establish permission. A direct,
  unambiguous instruction needs no second ceremonial confirmation.
- `FAIL` with `decision: retry` blocks. A recorded failed criterion may proceed
  through the flow's explicit dialog override only: `answer_file` must point to
  the exact selected override for the current overall tree and contract. Missing
  or NOT_RUN required evidence cannot be overridden as a successful exercise.
- `NOT_APPLICABLE`, decision continue is valid only for live.required false.

Generate the delivery scenario table from these records, retaining failures and
exceptions. `live-gate` checks completeness/identity; AI verify checks whether the
actual observations support the criterion and any scoped exception.

## Runtime library

Bootstrap freezes the helper, flow and complete planning toolkit. Installed flows reference a content-hashed
skill library; updates retain older libraries, including legacy `skills/` paths,
so active runs keep their instructions. Do not edit those retained libraries.
Temporary helpers/verify agents receive exact review/evidence skill paths because
they do not inherit stage skills. Removal still requires stopping package users.

## Behavioral delta

After refinement, Plan derives `plan/delta.md` from the settled plan and
records `spec: {slug, delta_sha256, non_live}` in `project.json`. `non_live`
maps scenario IDs to a planned check and its rationale. Live criteria set
`scenario` to the matching ID from the delta and `requirement` to that
scenario's requirement ID. A task with no behavior change records only
`spec: {skip_reason}` and has no delta file.

`helper spec-plan` validates IDs, coverage and the baseline before approval.
The C4 approval presentation includes the actual delta bytes as Markdown
and requires a renewed approval when they change. Canonical requirements have
a stable `### Requirement: DOMAIN-REQ-001 — Title` heading in a final
`## Requirements` section. The delta prefixes the requirement ID with its
domain directory, as shown in the [skill](../skills/delta-spec-contract/SKILL.md).

The optional `checks.preflight` group uses read-only short commands and
produces a receipt on the full candidate. The coordinator runs preflight before
launching product review. Keep broad suites in the existing gates.

After the accepted live stage, `helper spec-sync` applies the operations and
archives the original delta and a sanitized handoff with acceptance statuses.
When live-run was accepted with a waiver or an explicit FAIL override, every
requirement with a non-PASS mapped criterion stays at its baseline and is listed
in `handoff.json` `deferred_requirements`; the rest of the delta is published.
Requirement IDs are unique across all domains of one delta.
`helper spec-verify` checks the tree and archive without writing. The merge
coordinator uses `--against-base` before requesting fast-forward approval.
