package stock

import "testing"

func TestReserveMoreThanLeft(t *testing.T) {
	s := New(map[string]int{"lamp": 3})
	if err := s.Reserve("lamp", 5); err == nil {
		t.Error("5 pieces reserved, only 3 are left")
	}
	if got := s.Left("lamp"); got != 3 {
		t.Errorf("%d pieces left after a refused order, want 3", got)
	}
}
