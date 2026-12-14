#!/usr/bin/env bash
# Print a Python 3.11+ interpreter that can import PyYAML. Prefer the uv venv
# provisioned by scripts/provision.sh, then interpreters on PATH.
set -u

for candidate in "${REPO_PYTHON:-}" "$HOME/.venv/bin/python3" python3 python3.13 python3.12 python3.11; do
    [ -n "$candidate" ] || continue
    if "$candidate" -c 'import tomllib, yaml' >/dev/null 2>&1; then
        printf '%s\n' "$candidate"
        exit 0
    fi
done

printf 'no Python >= 3.11 with PyYAML found; run ./install to provision %s/.venv\n' "$HOME" >&2
exit 1
