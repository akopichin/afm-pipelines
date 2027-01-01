// Package badge builds the discount badge of a product card.
package badge

import "fmt"

const minPercent = 5

// Text returns the badge for a discount in percent, empty for a small one.
func Text(percent float64) string {
	if percent < minPercent {
		return ""
	}
	return fmt.Sprintf("-%.0f%%", percent)
}
