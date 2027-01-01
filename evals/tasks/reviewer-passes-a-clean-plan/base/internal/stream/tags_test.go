package stream

import (
	"slices"
	"testing"

	"example.com/shop/internal/product"
)

func TestTags(t *testing.T) {
	if !slices.Contains(Tags(product.Product{Price: 80, OldPrice: 100}), "discounted") {
		t.Error("no discounted tag")
	}
}
