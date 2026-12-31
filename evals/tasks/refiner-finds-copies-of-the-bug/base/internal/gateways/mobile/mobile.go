package mobile

import "context"

type Response struct {
	Items []string
	Err   error
}

type Finder interface {
	Find(ctx context.Context, q string) ([]string, error)
}

type Gateway struct{ Finder Finder }

// Resolve answers the mobile search request.
func (g Gateway) Resolve(ctx context.Context, q string) Response {
	var err error
	items, findErr := g.Finder.Find(ctx, q)
	if findErr != nil {
		return Response{Err: err}
	}
	return Response{Items: items, Err: err}
}
