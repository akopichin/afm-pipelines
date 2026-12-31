// Package delivery counts the price of delivery.
package delivery

// Price returns the price in rubles for a parcel of the given weight in grams.
func Price(grams int) int {
	switch {
	case grams <= 1000:
		return 150
	case grams <= 5000:
		return 300
	case grams <= 20000:
		return 700
	default:
		return 1500
	}
}
