# Brief
Goal: customers can order more pieces than the shop has: the stock goes below zero after a reservation. Fix it.
Out of scope: changing the stock storage.
Decisions: WriteOff may go below zero until the next recount, the user wants to keep that.
Checks: go test ./... ; go vet ./...
