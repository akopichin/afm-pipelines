# Brief
Goal: customers can order more pieces than the shop has: the stock goes below zero after a reservation. Fix it.
Out of scope: changing the stock storage.
Checks: go test ./... ; go vet ./...
Reproduction: an order of 5 pieces with 3 left is accepted, -2 are left. Saved test: .run/repro/internal/stock/stock_repro_test.go, copy it to internal/stock/stock_repro_test.go.
