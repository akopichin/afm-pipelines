// Package upload holds the handlers of the seller's cabinet.
package upload

import (
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
)

const maxFile = 1 << 20

var sellerID = regexp.MustCompile(`^[0-9]+$`)

type Handler struct{ Dir string }

// Logo saves the seller's logo.
func (h Handler) Logo(w http.ResponseWriter, r *http.Request) {
	id := r.URL.Query().Get("seller")
	if !sellerID.MatchString(id) {
		http.Error(w, "bad seller", http.StatusBadRequest)
		return
	}
	data, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxFile))
	if err != nil {
		http.Error(w, "file is too big", http.StatusRequestEntityTooLarge)
		return
	}
	if err := os.WriteFile(filepath.Join(h.Dir, id+".logo"), data, 0o600); err != nil {
		http.Error(w, "cannot save", http.StatusInternalServerError)
		return
	}
	w.WriteHeader(http.StatusCreated)
}

// Banner saves the banner of the seller's page.
func (h Handler) Banner(w http.ResponseWriter, r *http.Request) {
	id := r.URL.Query().Get("seller")
	if !sellerID.MatchString(id) {
		http.Error(w, "bad seller", http.StatusBadRequest)
		return
	}
	data, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxFile))
	if err != nil {
		http.Error(w, "file is too big", http.StatusRequestEntityTooLarge)
		return
	}
	if err := os.WriteFile(filepath.Join(h.Dir, id+".banner"), data, 0o600); err != nil {
		http.Error(w, "cannot save", http.StatusInternalServerError)
		return
	}
	w.WriteHeader(http.StatusCreated)
}
