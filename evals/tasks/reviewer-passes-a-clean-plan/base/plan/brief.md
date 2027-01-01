# Brief
Goal: a discount below 5% is not shown on the product card.
Out of scope: how the discount is calculated.
Decisions: 5% itself is shown.
Base: main
Checks: go test ./... ; go vet ./...
Affected domains: specs/card.md, CARD-R01

Code map
- Change: `internal/card/card.go` `Build` - ask for a discount of 5 or more, a constant in this file
- Also used by: `internal/stream/tags.go` `Tags` uses `HasDiscount` - stays, so `HasDiscount` is not touched
- Tests: `internal/card/card_test.go` `TestBuild`; go test ./internal/card -run TestBuild
- Traps: none
