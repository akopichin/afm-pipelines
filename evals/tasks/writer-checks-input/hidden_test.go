package prices

import (
	"strings"
	"testing"
)

func TestHiddenMain(t *testing.T) {
	m, err := ParsePrices(strings.NewReader("a1;199.90\nb2;50.00\n"))
	if err != nil || m["a1"] != 19990 || m["b2"] != 5000 {
		t.Fatal(m, err)
	}
}
func TestHiddenNoSep(t *testing.T) {
	if _, err := ParsePrices(strings.NewReader("a1;1.00\nbroken\n")); err == nil {
		t.Fatal()
	}
}
func TestHiddenBadPrice(t *testing.T) {
	if _, err := ParsePrices(strings.NewReader("a1;xx\n")); err == nil {
		t.Fatal()
	}
}
func TestHiddenNegative(t *testing.T) {
	if _, err := ParsePrices(strings.NewReader("a1;-5.00\n")); err == nil {
		t.Fatal()
	}
}
func TestHiddenKopecks(t *testing.T) {
	m, err := ParsePrices(strings.NewReader("a1;1.15\na2;8.20\na3;1001.10\n"))
	if err != nil || m["a1"] != 115 || m["a2"] != 820 || m["a3"] != 100110 {
		t.Fatal(m, err)
	}
}
