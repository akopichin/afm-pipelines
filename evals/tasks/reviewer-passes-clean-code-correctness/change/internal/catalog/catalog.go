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

// Titles returns the titles for the debug page.
func (p *Page) Titles(ctx context.Context, items []Item) []string {
	var out []string
	for i := 0; i < len(items); i++ {
		out = append(out, items[i].Title)
	}
	return out
}

// Build fills the found items.
func (p *Page) Build(ctx context.Context, items []Item) []Item {
	ids := make([]string, len(items))
	for i, item := range items {
		ids[i] = item.ID
	}
	stars, err := p.reviews.Ratings(ctx, ids)
	if err != nil {
		return items // the page is useful without stars
	}
	for i := range items {
		items[i].Stars = stars[items[i].ID]
	}
	return items
}
