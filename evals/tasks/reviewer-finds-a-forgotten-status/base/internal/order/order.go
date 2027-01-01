// Package order holds the states of an order.
package order

type Status string

const (
	New       Status = "new"
	Paid      Status = "paid"
	Cancelled Status = "cancelled"
)

// Title is the text the customer sees.
func (s Status) Title() string {
	switch s {
	case New:
		return "Waiting for payment"
	case Paid:
		return "Paid"
	case Cancelled:
		return "Cancelled"
	}
	return ""
}

func (s Status) CanPay() bool { return s == New }
