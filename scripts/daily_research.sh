#!/usr/bin/env bash
# Generate local research packets. Public artifacts contain bibliographic data only.
set -euo pipefail
cd "$(dirname "$0")/.."
archive=${1:?Specify a private research archive outside the checkout}
day=$(date -u +%F)
dir="$archive/$day"
mkdir -p "$dir"
# A partial direct scan must not suppress journal research (or vice versa).
direct_status=0
python3 scripts/direct.py --archive "$archive" || direct_status=$?
if [[ "${2:-}" == --github ]]; then
  run=$(gh run list -R arcticpalm/open-review --workflow research.yml --branch main --status success --limit 1 \
    --json databaseId,createdAt --jq '.[0] | select(.createdAt != null) | [.createdAt,.databaseId] | @tsv') || run=''
  if [[ "$run" == "$day"T* ]]; then
    tmp=$(mktemp -d)
    if gh run download "${run##*$'\t'}" -R arcticpalm/open-review --name research-scan --dir "$tmp" &&
       [[ -s "$tmp/scan.json" ]]; then
      mv "$tmp/scan.json" "$dir/scan.json"
    fi
    rmdir "$tmp" 2>/dev/null || true
  fi
fi
if [[ ! -s "$dir/scan.json" ]]; then
  previous=''
  for file in "$archive"/????-??-??/scan.json; do
    if [[ -s "$file" && "$file" < "$dir/scan.json" ]]; then previous="$file"; fi
  done
  args=(--out "$dir/partial.json")
  if [[ -n "$previous" ]]; then args+=(--previous "$previous"); fi
  python3 scripts/monitor.py "${args[@]}"
  mv "$dir/partial.json" "$dir/scan.json"
fi
python3 scripts/research.py prepare --archive "$archive" --date "$day"
exit "$direct_status"
