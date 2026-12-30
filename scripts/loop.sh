#!/usr/bin/env bash
# Refresh loop: rebuilds the data every 30 minutes for about 5 hours 40 minutes, commits any change, then starts its
# own next copy, so the site keeps refreshing even when GitHub's scheduler is slow to start scheduled runs.
set -u
END=$(( $(date +%s) + 340 * 60 ))
git config user.name "corporate-dashboard bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
while :; do
  python3 scripts/build_data.py || echo "build failed, will try again"
  git add -A data
  if ! git diff --cached --quiet; then
    git commit -q -m "Data $(date -u +%Y-%m-%d\ %H:%M) UTC"
    for i in 1 2 3; do
      { git pull -q --rebase -X theirs origin main || { git rebase --abort; false; }; } && git push -q origin HEAD:main && break
      sleep 10
    done
  fi
  [ $(( $(date +%s) + 30 * 60 )) -ge $END ] && break
  sleep 1800
done
# start the next copy (a newer request waits for this run to end, see concurrency in the workflow)
gh api -X POST "repos/${GITHUB_REPOSITORY}/actions/workflows/refresh.yml/dispatches" -f ref=main || echo "could not start the next run"
