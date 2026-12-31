// Package i18n loads translations at start.
package i18n

// Only the keys from this list are loaded from the translation service.
var keys = []string{
	"button.buy",
	"label.sale",
	"label.new",
	"label.hit",
}

var texts = load(keys)

// load stands for the call to the translation service.
func load(keys []string) map[string]string {
	out := map[string]string{}
	for _, k := range keys {
		out[k] = "text of " + k
	}
	return out
}

// Text returns the translation, or an empty string when the key was not loaded.
func Text(key, lang string) string { return texts[key] }
