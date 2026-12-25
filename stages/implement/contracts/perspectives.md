# Choosing reviewers by the diff

Choose the perspectives for each unit (section, batch) after its writer is done, from the finished
diff and not from the plan. This is the only place that defines the choice.

- Always: `correctness`, `tests`, `spec`.
- `reliability` - only when the change touches concurrency, shared state, I/O, retries, timeouts,
  cancellation, shutdown or resource cleanup.
- `simplicity` - only when it adds files, types or interfaces, or more than ~150 changed lines of
  non-test code. Also always after the complexity check reported something, see Complexity in `coordinate.md`.
- `security` - only when it touches access rights, secrets, input from outside or running commands.

The stage prompt may name a minimum; the diff can add to it, never remove from it.
Record the chosen perspectives with the reason. An unselected perspective is not missing coverage.
In round 2 and later re-run only the perspectives that had findings.
