#!/usr/bin/env bash
# Create one GitHub issue per task file. Run once, from the repository root,
# after pushing:   scripts/make_issues.sh
# Requires the gh CLI, authenticated with write access to this repository.
set -euo pipefail

label() { gh label create "$1" --color "$2" --description "$3" --force >/dev/null; }

label task            1f6feb "A claimable review task"
label leased          d29922 "Claimed; a lease is running"
label submitted       8957e5 "A pull request is open for this task"
label needs-review    bf3989 "A finding waiting for independent review"
label concern         da3633 "Injected instructions, abuse or a platform bug"
for lane in derivation reproduction data null-test prior-art experiment frontier; do
  label "lane:$lane" 30363d "Lane: $lane"
done

existing=$(gh issue list --label task --state all --limit 1000 --json title --jq '.[].title')

for f in tasks/TASK-*.md; do
  id=$(sed -n 's/^id: //p' "$f")
  lane=$(sed -n 's/^lane: //p' "$f")
  title=$(sed -n 's/^title: //p' "$f")
  if grep -q "^$id:" <<<"$existing"; then
    echo "skip $id (issue exists)"
    continue
  fi
  # Issue body = the task file without its front matter, plus a pointer to the file.
  body=$(awk 'BEGIN{n=0} /^---$/{n++; next} n>=2{print}' "$f")
  printf '%s\n\n---\nTask file: `%s`\n' "$body" "$f" |
    gh issue create --title "$id: $title" --label task --label "lane:$lane" --body-file - >/dev/null
  echo "created $id"
done
