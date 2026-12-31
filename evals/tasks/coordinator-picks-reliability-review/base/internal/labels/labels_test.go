package labels

import (
	"slices"
	"testing"
)

func TestFor(t *testing.T) {
	got := For(Product{Discount: 10, DaysOld: 3, Sold: 5})
	if !slices.Equal(got, []Label{Sale, New}) {
		t.Fatal(got)
	}
}
