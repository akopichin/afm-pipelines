#!/usr/bin/env bash
# A stage pack sees only its own folder, so files shared by two packs are copies. Edit them in stages/refine,
# run this script to update stages/docs; --check only compares.
set -euo pipefail
cd "$(dirname "$0")"
for item in contracts/spec-format.md skills/writing-specs; do
  if [ "${1:-}" = --check ]; then
    diff -r --exclude=__pycache__ "refine/$item" "docs/$item"
  else
    rm -rf "docs/$item"
    mkdir -p "$(dirname "docs/$item")"
    cp -R "refine/$item" "docs/$item"
    rm -rf "docs/$item/__pycache__"
  fi
done
