# Stock
- **STK-R01.** Pieces of an order that is not cancelled are not for sale.
  Evidence: `internal/stock/stock.go` `Free`, `TestFree`

# Finance report
- **FIN-R01.** The revenue of a day has all money received from customers that day, whatever happens to the order later.
  Evidence: `internal/report/report.go` `Revenue`
