package card

import (
	"testing"

	"example.com/shop/internal/product"
)

func TestBuild(t *testing.T) {
	got := Build("Lamp", product.Product{Price: 80, OldPrice: 100})
	if want := (Card{Title: "Lamp", Price: 80, OldPrice: 100, Badge: "-20%"}); got != want {
		t.Errorf("got %+v, want %+v", got, want)
	}
}
