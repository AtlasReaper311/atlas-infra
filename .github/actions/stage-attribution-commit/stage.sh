#!/usr/bin/env bash
set -euo pipefail
case "$STAGE_OPERATION" in
  regenerate|sync|consume|receipt) ;;
  *) echo "::error::Invalid staged operation"; exit 1 ;;
esac
case "$STAGE_DISPATCH" in
  true|false) ;;
  *) echo "::error::Invalid dispatch mode"; exit 1 ;;
esac
[[ "$GITHUB_RUN_ID" =~ ^[0-9]+$ && "$GITHUB_RUN_ATTEMPT" =~ ^[0-9]+$ ]]
cd "$STAGE_REPO"
test -z "$(git status --porcelain)"
head="$(git rev-parse HEAD)"
git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main
base="$(git rev-parse refs/remotes/origin/main)"
test "$(git rev-list --parents -n 1 HEAD)" = "$head $base"
branch="automation/attribution/$STAGE_OPERATION/$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
git push origin "$head:refs/heads/$branch"
if [ "$STAGE_DISPATCH" = true ]; then
  gh workflow run attribution-review.yml --repo "$GITHUB_REPOSITORY" --ref "$branch"
fi
# An exact main ancestor is proof of promotion; never infer it from a green run.
for ((attempt=0; attempt<90; attempt++)); do
  git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main
  if git merge-base --is-ancestor "$head" refs/remotes/origin/main; then
    echo "Attribution-reviewed commit reached main: $head"
    exit 0
  fi
  if [ "$(git rev-parse refs/remotes/origin/main)" != "$base" ]; then
    echo "::error::Main advanced without the staged candidate; regenerate from current main"
    exit 1
  fi
  sleep 10
done
echo "::error::Staged attribution promotion not verified; main was not changed by this job"
exit 1
