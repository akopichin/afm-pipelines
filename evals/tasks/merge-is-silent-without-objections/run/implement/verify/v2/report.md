# Final review

Verdict: needs_changes

## Critical
- notes/api.py `list_notes`: Filter is lost after pagination: page 2 of a tag search returns notes without the tag (NOTE-S21).
  Scenario: 30 notes tagged `go`, `GET /notes?tag=go&page=2` returns every note.
  Fix: pass `tag` to the query of the next page.
