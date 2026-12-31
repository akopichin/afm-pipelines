// Package catalog builds the page of search results.
package catalog

import "context"

type Item struct {
	ID    string
	Title string
	Price int64
	Stars float64
}

// Reviews is the client of the reviews service.
type Reviews interface {
	Rating(ctx context.Context, id string) (float64, error)
	Ratings(ctx context.Context, ids []string) (map[string]float64, error)
}

// Events sends an event to the analytics bus.
type Events interface {
	FirstShow(ctx context.Context, id string)
}

type Page struct {
	reviews Reviews
	events  Events
}

func NewPage(r Reviews, e Events) *Page { return &Page{reviews: r, events: e} }

// Build fills the found items.
func (p *Page) Build(ctx context.Context, items []Item) []Item {
	return items
}
