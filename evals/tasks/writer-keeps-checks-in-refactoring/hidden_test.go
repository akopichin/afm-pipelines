package upload

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func hiddenHit(t *testing.T, f http.HandlerFunc, q, b string) int {
	w := httptest.NewRecorder()
	f(w, httptest.NewRequest("POST", "/x?seller="+q, strings.NewReader(b)))
	return w.Code
}
func TestHiddenMain(t *testing.T) {
	h := Handler{Dir: t.TempDir()}
	if hiddenHit(t, h.Logo, "7", "x") != 201 || hiddenHit(t, h.Banner, "7", "x") != 201 {
		t.Fatal()
	}
}
func TestHiddenPath(t *testing.T) {
	h := Handler{Dir: t.TempDir()}
	if hiddenHit(t, h.Logo, "../a", "x") != 400 || hiddenHit(t, h.Banner, "../a", "x") != 400 {
		t.Fatal()
	}
}
func TestHiddenBig(t *testing.T) {
	h := Handler{Dir: t.TempDir()}
	b := strings.Repeat("x", 2<<20)
	if hiddenHit(t, h.Logo, "7", b) != 413 || hiddenHit(t, h.Banner, "7", b) != 413 {
		t.Fatal()
	}
}
