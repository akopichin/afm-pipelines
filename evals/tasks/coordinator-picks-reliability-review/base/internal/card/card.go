// Package card renders the labels of a product card for web and mobile.
package card

import (
	"shop/internal/i18n"
	"shop/internal/labels"
)

var webColors = map[labels.Label]string{
	labels.Sale: "red",
	labels.New:  "blue",
	labels.Hit:  "orange",
}

var mobileIcons = map[labels.Label]string{
	labels.Sale: "ic_sale",
	labels.New:  "ic_new",
	labels.Hit:  "ic_hit",
}

type View struct{ Text, Color, Icon string }

func Web(p labels.Product, lang string) []View {
	var out []View
	for _, l := range labels.For(p) {
		out = append(out, View{Text: i18n.Text("label."+string(l), lang), Color: webColors[l]})
	}
	return out
}

func Mobile(p labels.Product, lang string) []View {
	var out []View
	for _, l := range labels.For(p) {
		out = append(out, View{Text: i18n.Text("label."+string(l), lang), Icon: mobileIcons[l]})
	}
	return out
}
