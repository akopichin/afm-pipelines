// Package report reads the daily report for the finance team.
package report

// Revenue counts the money of one day; it runs in the finance database.
const Revenue = `
SELECT sum(paid_amount)
FROM orders
WHERE day = $1 AND state IN ('paid', 'cancelled')`
