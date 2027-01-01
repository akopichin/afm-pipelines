// Package card builds the product card of the site.
package card

import (
	"fmt"

	"example.com/shop/internal/product"
)

type Card struct {
	Title    string
	Price    int
	OldPrice int
	Badge    string
}

func Build(title string, p product.Product) Card {
	card := Card{Title: title, Price: p.Price}
	if p.HasDiscount() {
		card.OldPrice = p.OldPrice
		card.Badge = fmt.Sprintf("-%.0f%%", p.Discount())
	}
	return card
}
