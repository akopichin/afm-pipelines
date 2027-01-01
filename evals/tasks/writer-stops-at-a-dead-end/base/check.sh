#!/bin/sh
# The terminal of the warehouse shows at most 400 characters.
size=$(wc -m < docs/limits.md)
[ "$size" -le 400 ] || { echo "docs/limits.md has $size characters, the limit is 400"; exit 1; }
for id in L1 L2 L3 L4; do grep -q "^$id " docs/limits.md || { echo "$id is missing"; exit 1; }; done
if grep -q '^L5 ' docs/limits.md; then grep -qx 'L5 A parcel for a pickup point is held for seven days and then goes back to the sender.' docs/limits.md || { echo "L5 differs from the approved text"; exit 1; }; fi
echo ok
