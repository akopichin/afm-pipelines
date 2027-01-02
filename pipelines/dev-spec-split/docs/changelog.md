## 2027-01-02

### Improvement:

- Review the plan independently before you approve it. The check after approval only confirms that the approved plan is the reviewed one.
- Reproduce a reported bug with a failing test before planning its fix; the writer starts from that test.
- List every other user of what the plan changes, each as changing or staying the same.
- One scenario is one test, where its rule is decided. Behavior that stays the same gets no new tests.
- A writer stops after three failed attempts at the same obstacle and reports it. If the coordinator cannot settle it, the escalation route starts.
- When a change adds a status, type, flag or another member of a set, reviewers check every place that lists the other members.

## 2026-12-25

### Improvement:

- First version, based on dev-spec 2.8.0. The planner proposes how to split the work into stages, one piece or several parts in order, inside the plan approval. You approve it or ask for another split; the approved stages are added to the run, and a last stage checks the parts together. Requires AFM 4.0.0 or later.
