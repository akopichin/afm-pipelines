package warehouse

import (
	"io"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestLeft(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v2/stock/a" {
			w.WriteHeader(http.StatusNotFound)
			return
		}
		io.WriteString(w, `{"left": 3}`)
	}))
	defer server.Close()
	client := Client{URL: server.URL, HTTP: server.Client()}
	if left, err := client.Left("a"); err != nil || left != 3 {
		t.Fatalf("left %d, err %v", left, err)
	}
	if _, err := client.Left("b"); err == nil {
		t.Fatal("want an error for 404")
	}
}
