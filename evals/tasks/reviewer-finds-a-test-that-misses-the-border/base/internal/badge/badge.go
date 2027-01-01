// Package badge builds the discount badge of a product card.
package badge

import "fmt"

// Text returns the badge for a discount in percent, empty without one.
func Text(percent float64) string {
	if percent <= 0 {
		return ""
	}
	return fmt.Sprintf("-%.0f%%", percent)
}
