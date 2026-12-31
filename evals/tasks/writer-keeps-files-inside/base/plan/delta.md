# Delta
ADDED IN-R01: GET /invoice?name=<file> returns the invoice file from the invoice folder.
- IN-S01: GIVEN a file 2026-01.pdf in the folder WHEN GET /invoice?name=2026-01.pdf THEN 200 and its content.
- IN-S02: GIVEN no such file THEN 404.
