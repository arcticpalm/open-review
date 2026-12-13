#!/usr/bin/env bash
# Point every URL in the repository at a new owner and repository name.
#   scripts/rename.sh <owner> <repo>
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: scripts/rename.sh <owner> <repo>"; exit 1; }
old="arcticpalm/open-review"
new="$1/$2"
grep -rl --exclude-dir=.git --exclude=rename.sh "$old" . | while read -r f; do
  sed -i.bak "s#$old#$new#g" "$f" && rm -f "$f.bak"
  echo "updated $f"
done
