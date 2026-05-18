# dry-age

A cross-platform CLI that tells your package managers to ignore newly
published versions of dependencies until they have been public for at
least N days.

This is a low-cost mitigation against supply-chain attacks that rely on
fast uptake of a freshly-published malicious version. Most malicious
package versions are detected and yanked within hours; a one-week
cooldown filters out the smash-and-grab class of incidents at the cost
of being one week behind on legitimate releases.

dry-age does not implement the cooldown itself — it configures the
feature in each supported tool's own user-level config file. The tool
does the enforcing; dry-age just sets the policy.

## Supported tools

| Tool | Setting key       | Min tool version | Value form         | User config file                                                |
| ---- | ----------------- | ---------------- | ------------------ | --------------------------------------------------------------- |
| uv   | `exclude-newer`          | `0.9.17` | `"N days"`       | `~/.config/uv/uv.toml` (Linux/macOS) · `%APPDATA%\uv\uv.toml`                                                                                        |
| npm  | `min-release-age`        | `11.10.0` | bare integer `N` | `~/.npmrc` (path from `npm config get userconfig`)                                                                                                     |
| poetry | `solver.min-release-age` | `2.4.0` | bare integer `N` | `~/.config/pypoetry/config.toml` (Linux/XDG) · `~/Library/Application Support/pypoetry/config.toml` (macOS) · `%APPDATA%\pypoetry\config.toml` (Windows). Honors `POETRY_CONFIG_DIR`. |
| bun  | `install.minimumReleaseAge` | `1.3.0` | integer seconds (days × 86400) | `~/.bunfig.toml` (honors `XDG_CONFIG_HOME`). |

Tools below the minimum version produce an `UPGRADE_REQUIRED` result and
are skipped — dry-age does not attempt to upgrade them for you.

Missing tools produce a `NOT_INSTALLED` result and are skipped silently;
dry-age is safe to run on a machine that only has one of the supported
package managers.

## Unsupported Tools

- **Deno**: only has a project config
- **pnpm**: pnpm already have a default config for 1 day
- **pdm**: has `--exclude-newer` in cli usage but no global config.

## Install

The project is not yet published. To use it from a checkout:

```sh
git clone <repo-url> dry-age
cd dry-age
uv sync                  # installs the project + deps into .venv
uv run dry-age --help
```

Once published, `uv tool install dry-age` (or `pipx install dry-age`)
will be the recommended path.

## Quick start

Inspect current state without changing anything:

```sh
uv run dry-age status
```

```
[uv]     v0.9.18 exclude-newer unset in /home/jens/.config/uv/uv.toml
[npm]    v11.10.0 min-release-age unset in /home/jens/.npmrc
[poetry] v2.4.1 solver.min-release-age unset in /home/jens/.config/pypoetry/config.toml
[bun]    v1.3.0 install.minimumReleaseAge unset in /home/jens/.bunfig.toml
```

Preview what an apply would do:

```sh
uv run dry-age apply --days 7 --dry-run
```

```
[uv]     v0.9.18 would write exclude-newer = '7 days' in /home/jens/.config/uv/uv.toml
[npm]    v11.10.0 would write min-release-age = '7' in /home/jens/.npmrc
[poetry] v2.4.1 would write solver.min-release-age = '7' in /home/jens/.config/pypoetry/config.toml
[bun]    v1.3.0 would write install.minimumReleaseAge = '604800' in /home/jens/.bunfig.toml
```

Write the setting:

```sh
uv run dry-age apply --days 7
```

```
[uv]     v0.9.18 wrote exclude-newer = '7 days' to /home/jens/.config/uv/uv.toml
[npm]    v11.10.0 wrote min-release-age = '7' to /home/jens/.npmrc
[poetry] v2.4.1 wrote solver.min-release-age = '7' to /home/jens/.config/pypoetry/config.toml
[bun]    v1.3.0 wrote install.minimumReleaseAge = '604800' to /home/jens/.bunfig.toml
```

Re-running with the same value is a no-op. Re-running with a different
value leaves the existing setting alone and tells you to use `--force`
if you really mean it:

```sh
$ uv run dry-age apply --days 14
[uv]     v0.9.18 exclude-newer is currently '7 days'; re-run with --force to overwrite with '14 days'

$ uv run dry-age apply --days 14 --force
[uv]     v0.9.18 overwrote exclude-newer = '14 days' to /home/jens/.config/uv/uv.toml
```

## Commands and flags

```
dry-age status [--tools uv,npm,poetry,bun] [--json]
dry-age apply --days N [--tools uv,npm,poetry,bun] [--force] [--dry-run] [--json]
```

- `--days N` — positive integer; required for `apply`.
- `--tools uv,npm,poetry,bun` — comma-separated subset of supported tools. Default
  is all registered tools.
- `--force` — overwrite an existing value that differs from the target.
- `--dry-run` — run the full decision tree but do not write anything.
- `--json` — emit `{"tools": [<record>, ...]}` instead of the text view.

`apply` is conservative by default. Without `--force`, an existing
setting written by you (or by something else) is preserved.

### JSON output

```sh
uv run dry-age status --json
```

```json
{
  "tools": [
    {
      "tool": "uv",
      "status": "ok",
      "detected_version": "0.9.18",
      "min_version": "0.9.17",
      "config_path": "/home/jens/.config/uv/uv.toml",
      "current_value": "7 days",
      "target_value": null,
      "message": "exclude-newer = '7 days' in /home/jens/.config/uv/uv.toml"
    }
  ]
}
```

The `status` field is one of `ok`, `no_op`, `blocked`,
`upgrade_required`, `not_installed`, `error`.

## Exit codes

- `0` — every selected tool ended in any informational outcome
  (`ok`, `no_op`, `blocked`, `upgrade_required`, `not_installed`).
- `1` — at least one tool ended in `error` (corrupt config, permission
  denied, etc.).
- `2` — CLI usage error (bad flag, unknown tool, non-positive `--days`).

## Development

Quality gates run via `uv run poe <task>`:

| Task              | What it does                  |
| ----------------- | ----------------------------- |
| `lint`            | `ruff check .`                |
| `format`          | `ruff format .`               |
| `typecheck`       | `pyright`                     |
| `test`            | `pytest .`                    |
| `check`           | All of the above, in order    |

Run `uv run poe check` before declaring work done.

Design and implementation notes live under `docs/superpowers/`:

- `docs/superpowers/specs/2026-05-14-dry-age-design.md` — design spec.
- `docs/superpowers/plans/2026-05-14-dry-age.md` — task-by-task plan.
