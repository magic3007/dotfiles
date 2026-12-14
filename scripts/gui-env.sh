#!/usr/bin/env bash
set -euo pipefail

[[ "$(uname)" == Darwin ]] || exit 0

secrets="${HARNESS_ENV_FILE:-$HOME/.common_shell_setup_local.sh}"
[[ -r "$secrets" ]] || exit 0

for var in KAFARA_API_KEY; do
    value="$(grep -m1 "^export ${var}=" "$secrets" | cut -d= -f2- | tr -d '"' || true)"
    [[ -n "$value" ]] || continue
    /bin/launchctl setenv "$var" "$value"
done
