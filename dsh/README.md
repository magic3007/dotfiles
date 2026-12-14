# dsh (DeepSeek Harness)

`dsh/profiles/tui/package.json` is the source of truth for the `tui` profile.
It mounts the `dsh-oc-tui` bundle on `@deepseek-ai/dsh-base`.

`scripts/config-merge.py` (`dsh-tui`) merges it into
`~/.dsh/profiles/tui/package.json`: repo keys win and extra machine-local keys
survive. `scripts/provision.sh` runs `dsh plugin --profile tui add -w
dsh-oc-tui` when the plugin is missing, which installs `node_modules`.

The package.json is merged, not linked, because `dsh plugin` rewrites it through
pnpm. Other profiles (`web`, `desktop`, `acp`, `superagent`) and TUI settings
stay machine-local under `~/.dsh`.

Shared skills come from `skills/` through the generated view
`~/.agents/skills` (`scripts/sync-skills.py`). `dsh-skill-filesystem` in the
`dsh-base` bundle scans that view as its `user-agents` root by default;
`skills.patch.yml` pins `agentsHome` to `~/.agents`, and `dshtui` passes it as
`--patch`. Pointing dsh at raw `skills/` would miss nested bundles, because dsh
only scans one level per root.

Alias: `dshtui` runs `dsh --profile tui --patch <dsh/skills.patch.yml>` (see
`shell/common.d/70-agents.sh`).
