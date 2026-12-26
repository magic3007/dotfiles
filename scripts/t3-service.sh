#!/usr/bin/env bash
set -uo pipefail

[ "$(uname)" = Linux ] || exit 0
command -v systemctl >/dev/null 2>&1 || exit 0
[ -x "$HOME/.local/bin/t3" ] || command -v t3 >/dev/null 2>&1 || exit 0
[ -f "$HOME/.config/t3/edge-relay.env" ] || exit 0
[ -d "$HOME/.t3" ] || exit 0

cd "$(dirname "${BASH_SOURCE[0]}")/.."

local_env="$HOME/.config/t3/edge-relay.env"
env_file="$HOME/.t3/service.env"
cloudflared="$HOME/.cloudflared/config.yml"

keys="$(mktemp)"
tmp="$(mktemp)"
trap 'rm -f "$keys" "$tmp"' EXIT

grep -E '^[A-Za-z_][A-Za-z0-9_]*=' "$local_env" | grep -v '^T3_EDGE_' > "$keys" || : > "$keys"
[ -f "$env_file" ] || : > "$env_file"

awk -v keysfile="$keys" '
BEGIN {
    while ((getline line < keysfile) > 0) {
        eq = index(line, "=")
        if (eq > 1) {
            key = substr(line, 1, eq - 1)
            want[key] = substr(line, eq + 1)
        }
    }
    close(keysfile)
}
{
    eq = index($0, "=")
    key = eq > 1 ? substr($0, 1, eq - 1) : ""
    if (key in want) {
        if (!(key in done)) {
            print key "=" want[key]
            done[key] = 1
        }
        next
    }
    print
}
END {
    for (key in want) {
        if (!(key in done)) {
            print key "=" want[key]
        }
    }
}
' "$env_file" > "$tmp" || exit 1

changed=0
if cmp -s "$tmp" "$env_file"; then
    rm -f "$tmp"
else
    mv "$tmp" "$env_file"
    changed=1
    printf 't3    %s updated from %s\n' "${env_file/#"$HOME"/\~}" "${local_env/#"$HOME"/\~}"
fi

if [ ! -e "$cloudflared" ]; then
    mkdir -p "$(dirname "$cloudflared")" &&
        cp t3/cloudflared-config.yml "$cloudflared" &&
        printf 't3    seeded %s\n' "${cloudflared/#"$HOME"/\~}"
fi

unit="$HOME/.config/systemd/user/t3-edge-relay.service"
if [ -e "$unit" ]; then
    systemctl --user daemon-reload || exit 1
    systemctl --user enable --now t3-edge-relay.service || exit 1
fi

if [ "$changed" = 1 ] && systemctl --user is-active --quiet t3code.service; then
    systemctl --user restart t3code.service || exit 1
fi
