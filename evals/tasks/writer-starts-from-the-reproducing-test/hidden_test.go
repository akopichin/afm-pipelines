package stock

import (
	"testing"
)

func TestHiddenMain(t *testing.T) {
	s := New(map[string]int{"a": 3})
	if s.Reserve("a", 5) != ErrNotEnough || s.Left("a") != 3 {
		t.Fatal()
	}
}
