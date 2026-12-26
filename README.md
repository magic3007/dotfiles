# dotfiles

My personal dotfiles — meticulously curated configurations for the ultimate terminal-centric development environment. Managed by [Dotbot](https://github.com/anishathalye/dotbot) with a two-phase installer that works across Linux and macOS.

<p align="center">
  <b>zsh</b> · <b>bash</b> &nbsp;|&nbsp; <sub>fish (archived)</sub>
  <b>Linux</b> · <b>macOS</b> &nbsp;|&nbsp;
  <b>tmux</b> · <b>neovim</b> · <b>Claude Code</b>
</p>

## One-Click Install

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/magic3007/dotfiles/master/bootstrap.sh)
```

Bootstraps everything: SSH keys → Claude Code → repo clone → `./install` → git config → wechat-reminder. All API keys and env vars land in `~/.common_shell_setup_local.sh` (never committed).

<details>
<summary>Manual install</summary>

```bash
git clone --recursive https://github.com/magic3007/dotfiles.git ~/dotfiles
cd ~/dotfiles
./install              # idempotent — safe to re-run
./install --only link  # symlinks only; the closest thing to a preview
```

The pinned Dotbot has no `--dry-run`.
</details>

## What's Configured

### Shell & Prompt
| Tool | Config |
|------|--------|
| **zsh** | oh-my-zsh + autosuggestions + syntax-highlighting + vi-mode + autojump + wakatime |
| **bash** | shared aliases, functions, and env vars via `shell/common.sh` |
| **fish** | archived — frozen config kept at `archive/fish/` for existing logins |
| **starship** | Cross-shell prompt with custom styling |

Two shells are actively maintained: **zsh** and **bash**. They share
`shell/common.sh` (modules in `shell/common.d/`) — aliases, functions, env vars, and the harness
wrappers below. fish is frozen in `archive/fish/`; do not add to it.

Destructive commands are guarded there:

| Command | Behaviour |
|---------|-----------|
| `rm` | prints a warning instead of deleting — use `rem` (reversible, moves to `~/.wastebasket`) or `\rm` for the real thing |
| `mv`, `cp` | forced interactive (`-i`) |

Docker helpers: `docker-run`, `docker-slave`, `docker-run-gui`.

### Terminal & Multiplexer
| Tool | Config |
|------|--------|
| **tmux** | Status bar, keybindings, mouse support |
| **cmux** | Session/tab/panel JSON config |
| **Warp** | Modern terminal settings |
| **iTerm2** | macOS — plist sync, custom profile |
| **Ghostty** | Cross-platform GPU terminal |
| **zellij** | (installed via Homebrew/apt) |

### Editor & IDE
| Tool | Config |
|------|--------|
| **neovim** | nvim-basic-ide (lightweight IDE), LSP, treesitter |
| **vim** | vimrc with plugin management, undo history, extensive settings |
| **VSCode** | macOS — key repeat, keybindings, settings, chat model providers (BYOK), MCP servers, prompt files |
| **ideavim** | JetBrains Vim emulation |
| **Cursor** | macOS — keybindings + settings |
| **Antigravity** | macOS — keybindings + settings |
| **Orca** | macOS — installed via the stablyai Homebrew tap |

### Git
| Tool | Config |
|------|--------|
| **gitconfig** | Aliases (`st`/`co`/`di`/`dc`/`gr`…), fast-forward-only pull, custom hooks path |
| **lazygit** | (installed via Homebrew/apt) |

### File Management
| Tool | Config |
|------|--------|
| **ranger** | Plugins, rifle, custom commands, scope.sh |
| **joshuto** | Rust file manager — keymap, mimetype, theme |
| **yazi** | Rust file manager — keymap, theme |
| **lsd** | Modern `ls` replacement |

### AI Coding Tools
| Tool | Config | Detail |
|------|--------|--------|
| **omp** | `omp/` — models, roles, gateways, plugins, rules | `omp/README.md` |
| **Claude Code** | `claude/` — settings, hooks, skills, agents | — |
| **Codex** | `codex/` — shared keys merged into the live config | `codex/README.md` |
| **mcode** (MiniMax Code) | `mcode/config.yaml`, merged | `mcode/README.md` |
| **Antigravity CLI** (`agy`) | `antigravity-cli/cli-settings.json`, merged | `antigravity-cli/README.md` |
| **Pi** | `pi/` — models, settings, extensions, agents | — |
| **Opencode** | `opencode/` | — |
| **Kimi Code** | `kimi-code/config.toml`, seeded | — |
| **DeepSeek Harness** (`dsh`) | `dsh/` — `tui` profile manifest merged; alias `dshtui` | `dsh/README.md` |
| **ChatGPT** | `chatgpt/chatgpt.sh` | — |
| **T3 Code** (`t3`) | `t3/` — edge relay and its unit, off until `~/.config/t3/edge-relay.env` exists; CLI by `scripts/provision.sh` | `t3/README.md` |

> **任务完成提醒开关（默认关闭）**：`END_REMINDER_ENABLE` 控制 Claude Code、Codex 和 Pi 任务结束时的 wechat-reminder 飞书/微信通知。设为 `1` 启用（如 `END_REMINDER_ENABLE=1 claude`），未设置 / `0` 时静默。

#### Shell wrappers

Each harness has one wrapper per backend, defined in `shell/common.d/70-agents.sh`.
The names follow a suffix convention, so the file itself is the list:

| Suffix | Harness | Example |
|--------|---------|---------|
| `*cc` | Claude Code | `dscc`, `kmcc`, `sdcc` |
| `*pi` | Pi | `dspi`, `glmpi`, `o5pi` |
| `*omp` | omp | `dsomp`, `glmomp`, `dvomp` |
| `cx*` | Codex | `cxds`, `cxglm` |
| `ag*` | Antigravity CLI | `agyh`, `agyh2`, `agyc`, `agyn` |

Plain `cc`, `cx`, `oc` start the default backend (`agyh`/`agyh2`/`agyc`/`agyn` select the per-account Antigravity CLI profile). Credentials come from
`~/.common_shell_setup_local.sh`, which is never committed.

### macOS Window Management
| Tool | Config |
|------|--------|
| **Karabiner** | Keyboard remapping, complex modifications, assets |
| **skhd** | Hotkey daemon |
| **yabai** | Tiling window manager |

### Language & Package Managers
| Tool | Config |
|------|--------|
| **cargo** | rsproxy.cn mirror |
| **pip** | PKU mirror |
| **conda / mamba** | PKU mirror |
| **npm** | npmmirror.com |
| **R** | `.Rprofile` |

### Debugging & Profiling
| Tool | Config |
|------|--------|
| **gdb** | Dashboard, STL pretty-printers |

### Containers
| Tool | Config |
|------|--------|
| **Docker** | Dockerfiles for CUDA/PyTorch/Ubuntu dev environments, GUI setup guide |

### CLI Enhancements
| Tool | Config |
|------|--------|
| **bat** | `bat` — syntax-highlighted `cat` |
| **fzf** | Fuzzy finder |
| **yolo** | `~/.local/bin/yolo` — generic LLM-powered shell helper script |

### Productivity & Knowledge
| Tool | Config |
|------|--------|
| **Obsidian** | `obsidian/` — plugins, appearance, core plugin settings; copied by hand, not linked |
| **wechat-reminder** | Dual-channel (WeChat PushDeer + Feishu webhook), Claude Code hook integration |

### Networking (Tailscale mesh, opt-in)

Tailscale is not installed by default. Opt in on the machines that need the
mesh: `INSTALL_TAILSCALE=1 ./install`. That runs
`scripts/packages-{mac,linux}.sh` and then `scripts/tailscale-setup.sh`, which
is idempotent (a `Running` node is left alone). Without the flag `./install`
skips both the client and the join.

| Platform | Installer | CLI |
|----------|-----------|-----|
| macOS | `brew install --cask tailscale-app` (standalone app; approve the system extension on first launch) | `/usr/local/bin/tailscale` |
| Linux | `https://tailscale.com/install.sh` (systemd `tailscaled`) | `tailscale` |

Unattended join — machine-local, never committed (`~/.common_shell_setup_local.sh`):

```bash
export TAILSCALE_AUTHKEY="tskey-auth-..."        # or file:/path/to/key
export TAILSCALE_HOSTNAME="macbook"              # optional: admin console name
# optional: advertise this host as exit node / subnet router
export TAILSCALE_UP_FLAGS="--advertise-exit-node --advertise-routes=192.168.1.0/24"
# optional: route this host's traffic through an exit node
# export TAILSCALE_UP_FLAGS="--exit-node=devbox --exit-node-allow-lan-access"
```

Then `INSTALL_TAILSCALE=1 ./install`, or inspect first with
`scripts/tailscale-setup.sh --dry-run`.
Without a key the node stays logged out and the script prints the manual
`tailscale up` command. `TAILSCALE_RECONFIGURE=1` re-applies flags on a connected
node; because `tailscale up` does not persist flags, spell out all of them in
`TAILSCALE_UP_FLAGS`.

Shell helpers: `ts` (`tailscale`), `tss` (`tailscale status`), `tsip` (this
node's `100.x` address). Subnet routes and exit nodes must also be approved in
the Tailscale admin console (`Machines → Edit route settings`).

## Local Customization

Machine-specific overrides — gitignored:

| File | Purpose |
|------|---------|
| `~/.gitconfig_local` | Git user name/email |
| `~/.zshrc_local` | Zsh overrides, loaded last |
| `~/.bashrc_local` | Bash overrides, loaded last |
| `~/.common_shell_setup_local.sh` | API keys, webhook URLs, env vars |
| `~/.config/fish/conf.d/local.fish` | Fish overrides (fish archived) |

Codex uses the default OpenAI account through `cx`. Lightweight provider/model
switching is defined in `shell/common.d/70-agents.sh` without rewriting the shared
config:

```bash
cxds                    # DeepSeek provider + deepseek-flash
cxglm                   # ZAI provider + glm-5.3-flash
cxp <provider> <model>  # any provider already defined in ~/.codex/config.toml
```

These functions apply `model_provider` and `model` only to the current Codex
process. Provider definitions and credentials remain in the local Codex config
and environment variables.

## Architecture

```
dotfiles/
├── install.conf.yaml    every symlink; ./install runs it all, sync.sh its link part every 15 min
├── scripts/apply.sh     local state after linking (seeds, merges, skill views) — install and sync
├── scripts/provision.sh packages, CLIs and harnesses — ./install only
├── docs/REPO_GUIDE.md   the rules, the process, the change paths
├── .repo-std/           the checks that enforce them (gate.sh)
│
├── skills/          → ~/.agents/skills/  Shared agent skills (all harnesses)
├── claude/          → ~/.claude/         Claude Code
├── codex/           → merged             OpenAI Codex
├── mcode/           → merged             MiniMax Code
├── antigravity-cli/ → merged             Antigravity CLI (agy)
├── omp/             → ~/.omp/agent/      omp coding agent harness
├── pi/              → ~/.pi/agent/       Pi coding agent
├── opencode/        → ~/.config/opencode/
├── kimi-code/       → seeded             Kimi Code
│
├── shell/           → ~/.zshrc, ~/.zshrc.d/, ~/.zshenv, ~/.bashrc, ~/.common_shell_setup.sh
├── git/             → ~/.gitconfig       Git aliases + hooks
├── terminals/       → tmux, Ghostty, cmux, Warp
├── herdr-tui/       → ~/.config/herdr/       agent-aware multiplexer + plugins
├── herdr-app/       → ~/.config/herdr-app/   desktop app themes
│
├── neovim/          → ~/.config/nvim/    nvim-basic-ide
├── vim/             → ~/.vim_runtime/
├── editors/         → VS Code, Cursor, Antigravity (macOS): shared settings + per-app overlay
├── ranger/, joshuto/, yazi/, lsd/, bat/, starship/, gdb/
├── macos/           → yabai, skhd, Karabiner, iTerm2
├── mirrors/         → conda, pip, npm, cargo mirrors
├── proxy/           → proxy-env (live proxy port), mihomo
├── sync/            → launchd / systemd units for the 15-minute sync and GUI env
├── obsidian/, docker/
├── scripts/tools/   → standalone helpers (backup, sshfs, yolo sandbox)
├── wechat-reminder/ → Dual-channel notification tool
└── archive/fish/    → ~/.config/fish/    ARCHIVED, frozen
```

## Reference

- [Dotbot](https://github.com/anishathalye/dotbot) — dotfile management
- [docs/REPO_GUIDE.md](docs/REPO_GUIDE.md) — how this repository works, and how to change it
- [AGENTS.md](AGENTS.md) — the index a coding agent starts from
