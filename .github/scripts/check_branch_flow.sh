#!/usr/bin/env bash
# Branch-flow policy:
#   1. master / developer can never be the source branch of a PR.
#   2. A branch must be cut from master: it may not contain any commit made on
#      developer (developer's first-parent line since master). This catches both
#      "branched from developer" and "merged developer into my branch"
#      (including GitHub's "Update branch" / "Resolve conflicts" buttons on a
#      PR whose target is developer).
#   3. Merges inside the branch may only bring in master. Merging another
#      developer's branch into yours is rejected.
#
# Env: MASTER_REF, DEVELOPER_REF, HEAD_SHA, HEAD_REF, BASE_REF, EXEMPT_REGEX
set -euo pipefail

MASTER_REF=${MASTER_REF:-origin/master}
DEVELOPER_REF=${DEVELOPER_REF:-origin/developer}
HEAD_SHA=${HEAD_SHA:-HEAD}
HEAD_REF=${HEAD_REF:-}
BASE_REF=${BASE_REF:-}
EXEMPT_REGEX=${EXEMPT_REGEX:-}

fail=0
error() { echo "::error title=Branch flow::$*"; fail=1; }
show()  { git log -1 --format='    %h %an: %s' "$1"; }

for ref in "$MASTER_REF" "$DEVELOPER_REF" "$HEAD_SHA"; do
  if ! git rev-parse --verify --quiet "$ref^{commit}" >/dev/null; then
    echo "::error title=Branch flow::ref '$ref' not found (checkout needs fetch-depth: 0)"
    exit 2
  fi
done

# Rule 1 ------------------------------------------------------------------
case "$HEAD_REF" in
  master|developer)
    error "'$HEAD_REF' cannot be the source of a PR. Open the PR from a feature branch cut from master." ;;
esac

if [[ -n "$EXEMPT_REGEX" && "$BASE_REF" == "${DEVELOPER_REF##*/}" && "$HEAD_REF" =~ $EXEMPT_REGEX ]]; then
  echo "::warning title=Branch flow::'$HEAD_REF' is exempt (EXEMPT_REGEX): skipping rules 2-3"
  exit "$fail"
fi

# Rule 2 ------------------------------------------------------------------
dev_commits=$(comm -12 \
  <(git rev-list --first-parent "$MASTER_REF..$DEVELOPER_REF" | sort) \
  <(git rev-list "$MASTER_REF..$HEAD_SHA" | sort))
if [[ -n "$dev_commits" ]]; then
  error "This branch contains commits from developer (it was cut from developer, or developer was merged into it). Branches must be cut from master only."
  echo "  developer commits found:"
  while read -r c; do show "$c"; done <<<"$dev_commits"
fi

# Rule 3 ------------------------------------------------------------------
while read -r merge; do
  [[ -z "$merge" ]] && continue
  for parent in $(git rev-list --parents -n1 "$merge" | cut -d' ' -f3-); do
    if ! git merge-base --is-ancestor "$parent" "$MASTER_REF"; then
      error "Merge commit $(git log -1 --format='%h "%s"' "$merge") brings in a branch other than master. Do not merge other developers' branches into yours; only master may be merged in (use git pull --rebase)."
      break
    fi
  done
done <<<"$(git rev-list --merges "$MASTER_REF..$HEAD_SHA")"

if [[ $fail -eq 0 ]]; then
  echo "Branch flow OK: '${HEAD_REF:-$HEAD_SHA}' is cut from master and contains no other branch"
fi
exit "$fail"
