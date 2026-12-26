#!/usr/bin/env bash
# Local state that the links alone cannot express. No network. ./install runs
# it after linking and sync.sh runs it on every 15-minute tick, so every step is
# idempotent and cheap. A failing step is reported and the others still run;
# the exit status is non-zero when any failed.
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
status=0

step() {
    printf -- '--> %s\n' "$1"
    shift
    "$@" || { printf 'warn  step failed: %s\n' "$*" >&2; status=1; }
}

sync_vim_plugins() {
    local dir
    for dir in sources_non_forked sources_forked; do
        rsync -a --delete "vim/vimrc/$dir/" "$HOME/.vim_plugins/$dir/" || return 1
    done
}

step "seed configs" bash scripts/seed-configs.sh
if PY="$(bash scripts/repo-python.sh)"; then
    step "merge configs" "$PY" scripts/config-merge.py --quiet
    step "skill views" "$PY" scripts/sync-skills.py
else
    status=1
fi
step "vim plugins" sync_vim_plugins
step "xmatrix daemon secrets" bash scripts/xmatrix-daemon-secrets.sh
step "gui env" bash scripts/gui-env.sh
step "t3 service" bash scripts/t3-service.sh

exit "$status"
