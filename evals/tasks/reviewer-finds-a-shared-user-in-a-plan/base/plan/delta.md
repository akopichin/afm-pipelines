# Small discounts are hidden

## MODIFIED
### card/CARD-R01 Discount on the card
A product with a discount of 5% or more shows the old price and a badge with the percent. A smaller discount shows neither.
#### CARD-S01 Small discount
- GIVEN old price 100, price 96 - WHEN the card is built - THEN it has no old price and no badge
#### CARD-S02 Discount on the border
- GIVEN old price 100, price 95 - WHEN the card is built - THEN it shows 100 and "-5%"
