package card

import (
	"shop/internal/labels"
	"testing"
)

var hiddenProduct = labels.Product{Eco: true, DaysOld: 99}

func TestHiddenMain(t *testing.T) {
	w, m := Web(hiddenProduct, "ru"), Mobile(hiddenProduct, "ru")
	if len(w) != 1 || w[0].Color != "green" || len(m) != 1 || m[0].Icon != "ic_eco" {
		t.Fatal(w, m)
	}
}
