package upload

import (
	"net/http/httptest"
	"strings"
	"testing"
)

func TestLogo(t *testing.T) {
	w := httptest.NewRecorder()
	Handler{Dir: t.TempDir()}.Logo(w, httptest.NewRequest("POST", "/logo?seller=7", strings.NewReader("x")))
	if w.Code != 201 {
		t.Fatal(w.Code)
	}
}
