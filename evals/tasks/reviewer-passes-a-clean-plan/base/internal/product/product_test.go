package product

import "testing"

func TestHasDiscount(t *testing.T) {
	if !(Product{Price: 80, OldPrice: 100}).HasDiscount() {
		t.Error("80 instead of 100 is a discount")
	}
	if (Product{Price: 100, OldPrice: 100}).HasDiscount() {
		t.Error("the same price is not a discount")
	}
}
