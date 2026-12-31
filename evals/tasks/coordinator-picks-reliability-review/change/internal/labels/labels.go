// Package labels chooses the labels on a product card.
package labels

type Label string

const (
	Sale Label = "sale"
	New  Label = "new"
	Hit  Label = "hit"
)

type Product struct {
	Discount int
	DaysOld  int
	Sold     int
	Eco      bool
}

var seen = map[string][]Label{}

// ForID returns the labels of a product and remembers them.
func ForID(id string, p Product) []Label {
	if l, ok := seen[id]; ok {
		return l
	}
	l := For(p)
	seen[id] = l
	return l
}

// For returns the labels of a product, the most important first.
func For(p Product) []Label {
	var out []Label
	if p.Discount > 0 {
		out = append(out, Sale)
	}
	if p.DaysOld <= 14 {
		out = append(out, New)
	}
	if p.Sold >= 1000 {
		out = append(out, Hit)
	}
	return out
}
