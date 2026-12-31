# Delta
MODIFIED WH-R01: the number of pieces is read from `GET /v2/stock/{sku}` of the warehouse service, field `left`. Any status except 200 is an error.
- WH-S01: GIVEN the warehouse answers 3 WHEN the number is asked THEN 3.
- WH-S02: GIVEN the warehouse answers 404 THEN an error.
