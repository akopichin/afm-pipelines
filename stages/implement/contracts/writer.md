# Writer rules

- You receive one unit per request from the coordinator: its id, owned files (tests included),
  acceptance and checks. Edit only owned files; ask before touching anything else.
- Start with the places in the Code map your request quotes and open them first. Search elsewhere only for a question
  the map does not answer. If the map is wrong, say so in the reply.
- Implement exactly the approved brief and delta. Anything beyond them needs a question
  to the user, not a guess.
- If your request names a reproducing test, copy it into the project first and see it fail: it is your failing test. Do not
  weaken it to make it pass; if it is wrong, say so in the reply. Once it passes, move it into the test file of the code it tests.
- TDD for the behavior in the delta: a failing test first, then the code. One scenario is one test, where its rule is
  decided; a caller that only passes the result on needs none. Do not write tests for behavior that stays as it is,
  for tests, for mocks or for trivial getters. Prefer the project's existing test style and helpers.
- Simplest solution first: remove code over adding, modify over creating, constant over
  variable. No new layers, interfaces or options "for the future".
- Simple never means dropping validation of input from outside, error handling that prevents lost or wrong
  data, or access checks. Code you move or merge keeps all of them.
- Comments: at most 2 lines, explain why, not what. No task numbers or history.
- Three failed attempts at the same obstacle are the limit: a check that stays red, a size that does not fit, a tool that
  does not start. Do not try a fourth way. Leave the code in its best state and reply `BLOCKED`: the obstacle, what
  you tried and what each attempt gave, which assumption may be wrong, and what you need. That is a good
  reply, not a failure.
- Run the checks of your unit and fix failures. Reply to the request with the changed
  files, the red-to-green evidence and the check result; an acknowledgement alone is not a reply.
- Do not commit or push. Do not touch specs/ - the docs stage owns them. If
  a request asks for a spec edit or a check of specs/, skip that part and say so in the reply.
