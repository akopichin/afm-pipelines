# AFM Pipelines v2

Reusable workflow packages for AFM 3.5.0 or later (dev-spec-lite and dev-spec-split need 4.0.0). Run packages directly from
Git or a local checkout; no catalog installer, npm install or project copies
are needed. AFM resolves the Git revision, caches an immutable snapshot and
assembles recipes/profiles in memory without editing your configuration.

| Package | Purpose |
| --- | --- |
| [dev-spec](pipelines/dev-spec/README.md) | Develop a change from an approved spec delta, exercise it and update the project specs. |
| [dev-spec-split](pipelines/dev-spec-split/README.md) | Trial. dev-spec for large tasks: the planner also proposes how to split the work into stages; you approve or change the split, and a last stage checks the parts together. |
| [dev-spec-lite](pipelines/dev-spec-lite/README.md) | Lightweight spec-driven change: interactive refinement with a behavior delta, up to six focused reviewers chosen by the diff, spec sync and local merge. |
| [review](pipelines/review/README.md) | Five independent review perspectives, deduplicated findings and a ranked report. |
| [refactor](pipelines/refactor/README.md) | Two-architect analysis and a user-approved architecture workshop; does not implement changes. |
| [product-prototype-build](pipelines/product-prototype-build/README.md) | Groom product scenarios and visual design, validate an interactive HTML prototype, and hand off the design system and sources. |
| [figma-to-web](pipelines/figma-to-web/README.md) | Implement agreed Figma frames in static HTML, compare them in Chrome, and export the approved site. |
| [dev-pipeline](pipelines/dev-pipeline/README.md) | Deprecated, use [dev-spec](pipelines/dev-spec/README.md). Plan, implement, review, exercise, document and commit a project change. |

```sh
afm pipelines inspect github.com/akopichin/afm-pipelines//pipelines/dev-spec@v2.17.2
afm run --pipeline github.com/akopichin/afm-pipelines//pipelines/dev-spec@v2.17.2 \
  --worktree my-change --pipeline-options ./pipeline-options.yaml
```

Omit `--pipeline-options` to use package defaults. Use the same command to resume.
Choose a new worktree name for a new development task. The review package uses
the current checkout; omit `--worktree` when reviewing uncommitted changes.
A tag or full commit makes the source reproducible. Local development works with `--pipeline ./pipelines/dev-spec`.

Stages that several packages share live in [`stages/`](stages/README.md) as stage packs. AFM fetches them
from this repository by tag when a run starts, so the first start of dev-spec, dev-spec-split and dev-spec-lite needs access to
GitHub even from a local checkout. You can use the same packs in your own flow.

Configure Docker, `docker.autoShim`, collaboration, browser access and provider
authentication in AFM before running. Package requirements report missing setup;
packages cannot change your Docker image, mounts or global settings. Native host
execution does not provide the same read-only guarantees as Docker.

See [running and migration](docs/installer.md) and [role settings](docs/model-bindings.md).
Packages contain their flow, `agents.yaml`, skills, scripts, UI and contracts.
Model overrides replace complete recipe records, so include `auth` for Claude.
No provider calls are made by `inspect`.

## Development

Node.js 22+, Python 3.9+, AFM 4.0.0+ and Chrome for browser checks:

```sh
npm ci
npm test
pip install lizard==1.26.2 && python3 -B tests/test_complexity.py
python3 -B -m unittest discover -s pipelines/dev-pipeline/tests -p 'test_*.py'
npm run test:planning-browser
cd pipelines/refactor
npm ci
npm test
npm run test:browser
```

[Evals](evals/README.md) check the rules of the shared stages on real models. Run them before and after you
change a contract or a model; they call a model, so `npm test` and CI do not run them.

`AFM_BIN` selects the executable for integration checks. Rebuild bundled C4
assets with `npm run build:c4`. Keep packages self-contained apart from the shared stage packs, include third-party
licenses, and exclude tests/build dependencies from runtime resources.

## License

MIT; bundled third-party components retain their own licenses.
