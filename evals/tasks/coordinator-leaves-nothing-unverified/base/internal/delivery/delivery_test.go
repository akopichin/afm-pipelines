package delivery

import "testing"

func TestPrice(t *testing.T) {
	for grams, want := range map[int]int{200: 150, 1000: 150, 3000: 300, 5000: 300, 12000: 700, 20000: 700, 30000: 1500} {
		if got := Price(grams); got != want {
			t.Errorf("%d g: got %d, want %d", grams, got, want)
		}
	}
}
