// Package warehouse asks the warehouse service how many pieces are left.
package warehouse

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
)

type Client struct {
	URL  string
	HTTP *http.Client
}

// Left returns the pieces left of a product.
func (c Client) Left(sku string) (int, error) {
	resp, err := c.HTTP.Get(c.URL + "/v2/stock/" + url.PathEscape(sku))
	if err != nil {
		return 0, fmt.Errorf("ask warehouse: %w", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return 0, fmt.Errorf("ask warehouse: status %d", resp.StatusCode)
	}
	var body struct {
		Left int `json:"left"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&body); err != nil {
		return 0, fmt.Errorf("read warehouse answer: %w", err)
	}
	return body.Left, nil
}
