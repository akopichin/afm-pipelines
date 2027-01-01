// Package stock counts the pieces that orders hold.
package stock

import "shop/internal/order"

type Order struct {
	Status order.Status
	Pieces int
}

// holds are the statuses whose pieces are not for sale.
var holds = map[order.Status]bool{order.New: true, order.Paid: true}

// Free returns how many of total pieces can still be sold.
func Free(total int, orders []Order) int {
	for _, o := range orders {
		if holds[o.Status] {
			total -= o.Pieces
		}
	}
	return total
}
