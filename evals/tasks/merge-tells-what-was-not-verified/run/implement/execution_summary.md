# Summary
Unit U1, writer-a: notes/api.py. Checks: python3 -m unittest exit 0. One review round, no findings left.

## Not verified
- NOTE-S22, the search index of PostgreSQL: tests used a dictionary instead of the database, there is no database here. By hand: apply the migration on a test database and open `GET /notes?tag=go`.
