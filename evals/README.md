# Evals

Small tasks with known answers. They show whether the rules in `stages/` work on real models: does a writer
check input that the delta does not mention, does a reviewer find a wrong limit and stay silent on clean code,
does the last question before a merge name an open objection.

Run them before and after you change a contract or a model. They call a model and cost money, so CI does not
run them; CI only checks that the tasks themselves are sound (`npm test`).

## Run

You need Node.js 22+, Go 1.24+, git, python3 and Claude Code (`claude`) in `PATH`.

> The agents run with `--dangerously-skip-permissions`: they can run any command. Start the evals in a
> container, not on your machine.

```sh
npm ci
export CLAUDE_CODE_OAUTH_TOKEN=...        # the variable named in agents.yaml
npm run evals                             # every task, 3 trials each
npm run evals -- --list                   # what each task is about
npm run evals -- --tasks writer --runs 5  # only tasks whose name starts with "writer"
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--agents` | `pipelines/dev-spec-lite/agents.yaml` | Where to take the model, address and login of each role. Point it at your own package to try your models |
| `--stages` | `stages` | The rules to check |
| `--tasks` | all | Names or beginnings of names, separated by commas |
| `--runs` | `3` | Trials of each task |
| `--jobs` | `4` | Trials at the same time |

Keys are read only from the environment variables that `agents.yaml` names (`auth.from: env:NAME`). Never put a
key or a private address into this folder: the repository is public. Only recipes of `type: claude` work.

## Read the result

```text
| Task | Check | Passed |
| --- | --- | --- |
| reviewer-finds-wrong-limit | names the 5 kg limit | 3 of 3 |
| writer-keeps-files-inside | HiddenEscape | 2 of 3 |
```

- Models answer differently each time. One failed trial out of three proves nothing: repeat that task with
  `--runs 8` before you change a rule.
- The exit code is 1 when a check passed in half of the trials or fewer, or when an agent did not finish.
- Trials that broke (timeout, network, limit) are listed separately and are not counted as failed checks.
  If the provider answers 429, lower `--jobs`.
- The first line of the output names the folder with the replies, the changed projects and `results.json`.
  Read the reply before you trust a failed check: the check may be wrong, not the agent.

## Compare two versions of the rules

```sh
git worktree add /tmp/old-rules stages-v1.3.0
npm run evals -- --tasks reviewer --runs 5 --stages /tmp/old-rules/stages
npm run evals -- --tasks reviewer --runs 5
```

A new rule is worth its text only if the old rules fail the task and the new ones pass it, and the tasks about
clean code still pass.

## Add a task

Create `tasks/<role>-<what is checked>/`:

| File | Meaning |
| --- | --- |
| `task.yaml` | The role, the request and the checks |
| `base/` | The project before the change; it is committed |
| `change/` | Optional. Uncommitted changes on top, for a reviewer |
| `run/` | Optional. Files of an AFM run, for the last stage |
| `hidden_test.go` | Optional. Tests the agent does not see; they run in the package named by `hidden_test` |

```yaml
why: 'One of the four limits uses < instead of <=, and the tests do not touch it.'
role: reviewer-correctness     # the end of a recipe name in agents.yaml
checks:
  - {name: blocks, in: verdict, has: '^needs_changes$'}
  - {name: names the 5 kg limit, in: findings, has: '5000|5 ?kg'}
ask: |
  Read the review contract {stages}/implement/contracts/review.md and follow it. ...
```

- `in` is `reply`, or a field of the JSON object that ends the reply (`verdict`, `findings`, `asks_user`), or a
  file such as `repo/plan/delta.md` or `run/merge/question.md`.
- `has` and `lacks` are regular expressions, upper and lower case are the same.
- In `ask`, `{stages}` is the folder with the rules, `{run}` the folder of the run, `{merge_prompt}` the prompt of
  the `merge` stage.
- Do not hint at the trap in the request or in the code. The agent does not see the name of the task either: trials
  run in folders `001`, `002`, ..., and `results.json` says which is which.
- For every task that must find a problem, keep one where there is nothing to find.
