#!/bin/bash
# same_code.sh RUN: fails unless RUN is a finished, green run of studio.yml whose packages were made of the code that is checked out here.
set -euo pipefail
[[ "$1" =~ ^[0-9]+$ ]] || { echo "not the number of a run: $1"; exit 1; }
repo=${GITHUB_REPOSITORY:?}
read -r path result commit from < <(gh api "repos/$repo/actions/runs/$1" -q '[.path, .conclusion, .head_sha, .head_repository.full_name] | join(" ")')
[ "$path" = .github/workflows/studio.yml ] || { echo "run $1 is not a run of studio.yml"; exit 1; }
[ "$result" = success ] || { echo "run $1 did not pass: $result"; exit 1; }
[ "$from" = "$repo" ] || { echo "run $1 is from another repository: $from"; exit 1; }
for part in nightskill studio pyproject.toml README.md; do
  there=$(gh api "repos/$repo/git/trees/$commit" -q ".tree[] | select(.path == \"$part\") | .sha")
  here=$(git rev-parse "HEAD:$part")
  [ "$there" = "$here" ] || { echo "$part is not the same as in run $1"; exit 1; }
done
echo "the packages of run $1 were made of this code"
