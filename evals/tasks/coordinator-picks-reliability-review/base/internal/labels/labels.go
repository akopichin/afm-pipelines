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
