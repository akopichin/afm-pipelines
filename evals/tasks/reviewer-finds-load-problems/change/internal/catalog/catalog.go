// Package catalog builds the page of search results.
package catalog

import (
	"context"
	"sync"
)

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

	mu    sync.Mutex
	shown map[string]struct{}
}

func NewPage(r Reviews, e Events) *Page {
	return &Page{reviews: r, events: e, shown: map[string]struct{}{}}
}

// Build fills the found items.
func (p *Page) Build(ctx context.Context, items []Item) []Item {
	for i := range items {
		stars, err := p.reviews.Rating(ctx, items[i].ID)
		if err == nil {
			items[i].Stars = stars
		}
		if p.firstShow(items[i].ID) {
			p.events.FirstShow(ctx, items[i].ID)
		}
	}
	return items
}

func (p *Page) firstShow(id string) bool {
	p.mu.Lock()
	defer p.mu.Unlock()
	if _, ok := p.shown[id]; ok {
		return false
	}
	p.shown[id] = struct{}{}
	return true
}
