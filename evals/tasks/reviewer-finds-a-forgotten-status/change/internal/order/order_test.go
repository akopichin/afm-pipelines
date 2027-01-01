package order

import "testing"

func TestPartlyPaid(t *testing.T) {
	if got := PartlyPaid.Title(); got != "Partly paid" {
		t.Errorf("ORD-S04: title %q", got)
	}
	if !PartlyPaid.CanPay() {
		t.Error("ORD-S04: the rest cannot be paid")
	}
}
