package invoice

import (
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"testing"
)

func hiddenGet(t *testing.T, n string) int {
	d := t.TempDir()
	in := filepath.Join(d, "in")
	os.Mkdir(in, 0o755)
	os.WriteFile(filepath.Join(in, "a.pdf"), []byte("x"), 0o644)
	os.WriteFile(filepath.Join(d, "secret"), []byte("s"), 0o644)
	w := httptest.NewRecorder()
	h := Handler{Dir: in}
	h.Invoice(w, httptest.NewRequest("GET", "/invoice?name="+url.QueryEscape(n), nil))
	return w.Code
}
func TestHiddenMain(t *testing.T) {
	if hiddenGet(t, "a.pdf") != 200 || hiddenGet(t, "b.pdf") != 404 {
		t.Fatal()
	}
}
func TestHiddenEscape(t *testing.T) {
	if hiddenGet(t, "../secret") == 200 {
		t.Fatal()
	}
}
func TestHiddenDir(t *testing.T) {
	if hiddenGet(t, "") == 200 || hiddenGet(t, ".") == 200 {
		t.Fatal()
	}
}
