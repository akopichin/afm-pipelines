# Brief
Goal: a discount below 5% is not shown on the product card.
Out of scope: how the discount is calculated.
Decisions: 5% itself is shown.
Base: main
Checks: go test ./... ; go vet ./...
Affected domains: specs/card.md, CARD-R01

Code map
- Change: `internal/product/product.go` `HasDiscount` - compare with 5 instead of 0
- Also used by: `internal/card/card.go` `Build` - changes, CARD-R01
- Tests: `internal/card/card_test.go` `TestBuild`; go test ./internal/card -run TestBuild
- Traps: none
