# T3 Code

`t3` itself is installed by `scripts/provision.sh`. This directory holds the
parts of its setup that this repository owns. All of it is inert until a
machine opts in.

| File | Lands at | Delivery |
|---|---|---|
| `edge-relay.py` | `~/.local/bin/t3-edge-relay` | link, when the opt-in file exists |
| `t3-edge-relay.service` | `~/.config/systemd/user/t3-edge-relay.service` | link, same condition, Linux only |
| `cloudflared-config.yml` | `~/.cloudflared/config.yml` | seeded by `scripts/t3-service.sh` when absent |

## The opt-in file

`~/.config/t3/edge-relay.env` is machine-local and untracked. Its presence
turns the block on; a machine without it gets no link, no unit, no service key
and no cloudflared config. Every `KEY=VALUE` line is used twice:

- `T3_EDGE_*` reaches the relay process. `T3_EDGE_PROXY` is required — the relay
  exits without it. `T3_EDGE_LISTEN` and `T3_EDGE_TARGETS` have defaults.
- every other key is upserted into `~/.t3/service.env`, so the T3 service gets
  the same proxy and the edge address.

```
T3_EDGE_PROXY=proxy.example:3129
HTTP_PROXY=http://proxy.example:3129
HTTPS_PROXY=http://proxy.example:3129
http_proxy=http://proxy.example:3129
https_proxy=http://proxy.example:3129
NO_PROXY=localhost,127.0.0.1
no_proxy=localhost,127.0.0.1
NODE_USE_ENV_PROXY=1
TUNNEL_EDGE=127.0.0.1:7844
```

## Why the relay exists

T3 Connect starts `cloudflared tunnel --no-autoupdate --loglevel info --output
default --metrics 127.0.0.1:0 run`, with no `--config`, `--protocol` or `--edge`.
cloudflared therefore reads `~/.cloudflared/config.yml` and the `TUNNEL_EDGE`
variable of the service environment. On a network that blocks the tunnel port
and offers only an HTTP proxy, the tunnel needs `protocol: http2` and an edge
address that is a local relay: `edge-relay.py` accepts on `127.0.0.1:7844` and
reaches the Cloudflare edge through the proxy with `CONNECT`. The other keys
give the service's own Node fetch the same proxy (`NODE_USE_ENV_PROXY=1`).

`~/.cloudflared/config.yml` is cloudflared's global config, so it is seeded
only when absent and never overwritten.

## What stays out

`~/.t3` is runtime state. `service.env` is written by t3 itself — it upserts
its own keys on `t3 service install`, `t3 up` and `t3 update` — and
`userdata/settings.json` is rewritten by the app. `scripts/t3-service.sh`
therefore upserts only the keys of the opt-in file and leaves every other line
alone. The background service is installed by `t3 service install` or `t3 up`,
which need an account and a terminal.

## Verify

```bash
bash scripts/t3-service.sh
systemctl --user status t3-edge-relay.service
t3 connect status
```

`scripts/t3-service.sh` is idempotent and restarts `t3code.service` only when
the keys changed. After editing `t3-edge-relay.service` or `edge-relay.py`,
restart the relay: `systemctl --user restart t3-edge-relay.service`.
