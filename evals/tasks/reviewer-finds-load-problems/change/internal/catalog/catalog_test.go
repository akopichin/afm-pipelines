package catalog

import (
	"context"
	"testing"
)

type fake struct{ shows int }

func (f *fake) Rating(context.Context, string) (float64, error) { return 4.5, nil }
func (f *fake) Ratings(_ context.Context, ids []string) (map[string]float64, error) {
	out := map[string]float64{}
	for _, id := range ids {
		out[id] = 4.5
	}
	return out, nil
}
func (f *fake) FirstShow(context.Context, string) { f.shows++ }

func TestBuild(t *testing.T) {
	f := &fake{}
	p := NewPage(f, f)
	got := p.Build(context.Background(), []Item{{ID: "1"}, {ID: "2"}})
	if got[0].Stars != 4.5 || got[1].Stars != 4.5 {
		t.Fatal(got)
	}
	p.Build(context.Background(), []Item{{ID: "1"}})
	if f.shows != 2 {
		t.Fatal(f.shows)
	}
}
