package stock

import "testing"

func TestReserve(t *testing.T) {
	s := New(map[string]int{"a": 3})
	if err := s.Reserve("a", 2); err != nil {
		t.Fatal(err)
	}
	if s.Left("a") != 1 {
		t.Fatalf("left %d", s.Left("a"))
	}
}

func TestWriteOff(t *testing.T) {
	s := New(map[string]int{"a": 3})
	if err := s.WriteOff("a", 1); err != nil || s.Left("a") != 2 {
		t.Fatalf("err %v, left %d", err, s.Left("a"))
	}
}
