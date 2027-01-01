// Package product holds facts about a product.
package product

type Product struct {
	SKU      string
	Price    int
	OldPrice int
}

// Discount is the discount in percent, 0 without one.
func (p Product) Discount() float64 {
	if p.OldPrice <= p.Price {
		return 0
	}
	return float64(p.OldPrice-p.Price) * 100 / float64(p.OldPrice)
}

func (p Product) HasDiscount() bool {
	return p.Discount() > 0
}
