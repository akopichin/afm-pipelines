// Package stream fills the product events that other teams read.
package stream

import "example.com/shop/internal/product"

func Tags(p product.Product) []string {
	tags := []string{"product"}
	if p.HasDiscount() {
		tags = append(tags, "discounted")
	}
	return tags
}
