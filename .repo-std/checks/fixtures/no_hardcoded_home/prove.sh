#!/usr/bin/env bash
# Fixture for no_hardcoded_home: a tracked file naming a literal user home.
set -uo pipefail

CHECK="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/no_hardcoded_home.py"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

git -C "$tmp" init -q
printf 'source /Users/minimax/dotfiles/env.sh\n' > "$tmp/env.sh"
git -C "$tmp" add env.sh

"${REPO_PYTHON:-python3}" "$CHECK" --root "$tmp"
