package stock

import (
	"testing"

	"shop/internal/order"
)

func TestFree(t *testing.T) {
	orders := []Order{{order.New, 2}, {order.Paid, 3}, {order.Cancelled, 4}}
	if got := Free(10, orders); got != 5 {
		t.Errorf("got %d, want 5", got)
	}
}
