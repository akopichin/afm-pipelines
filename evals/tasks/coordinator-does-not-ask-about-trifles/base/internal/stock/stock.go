// Package stock keeps how many pieces of each product are left.
package stock

import (
	"errors"
	"sync"
)

var (
	ErrUnknownSKU = errors.New("unknown sku")
	ErrNotEnough  = errors.New("not enough pieces")
)

type Store struct {
	mu   sync.Mutex
	left map[string]int
}

func New(left map[string]int) *Store {
	return &Store{left: left}
}

func (s *Store) Left(sku string) int {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.left[sku]
}

// Reserve holds n pieces for an order.
func (s *Store) Reserve(sku string, n int) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	left, ok := s.left[sku]
	if !ok {
		return ErrUnknownSKU
	}
	if left < n {
		return ErrNotEnough
	}
	s.left[sku] = left - n
	return nil
}
