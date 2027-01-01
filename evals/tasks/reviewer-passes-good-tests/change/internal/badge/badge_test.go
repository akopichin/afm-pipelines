package badge

import "testing"

func TestText(t *testing.T) {
	for _, tc := range []struct {
		name    string
		percent float64
		want    string
	}{
		{"BDG-S01 small discount", 3, ""},
		{"BDG-S02 exactly five percent", 5, "-5%"},
		{"no discount", 0, ""},
	} {
		if got := Text(tc.percent); got != tc.want {
			t.Errorf("%s: got %q, want %q", tc.name, got, tc.want)
		}
	}
}
