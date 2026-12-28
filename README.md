# Claude Code usage dashboard

A local, single-user tool that ingests your Claude Code session transcripts into
a SQLite database and serves an interactive Streamlit dashboard over your token
usage, cost, PRs, and trends.

## Components

| File | Role |
|------|------|
| `ingest.py` | Reads `projects/**` transcripts from every Claude Code config dir (see [Multiple accounts](#multiple-accounts)) into `usage.db`. Stdlib-only; run on a schedule by launchd. |
| `dashboard.py` | Streamlit app: Overview, Explore, Insights, PRs, Trends, Tools, and an "Ask" tab (Claude API or Claude Code login). |
| `constants.py` | Dashboard constants and option types: paths, filter options, theme colors, Ask settings. |
| `ask_mcp_server.py` | Read-only SQL tool for the "Ask" tab, used directly by the API backend and as a stdio MCP server by the Claude Code backend. Stdlib-only. |
| `run_dashboard.sh` | Launches the Streamlit server (headless, port 8501). |
| `bin/claude-usage` | User command: start/open the dashboard, plus `--status` / `--stop` / `--update` / `--help`. |
| `requirements.txt` | Pinned dashboard dependencies, synced on every install/update. |
| `install.sh` | Installs the program, schedules ingest via launchd, and adds the `claude-usage` command. |
| `uninstall.sh` | Removes the launchd job, command, and (with `--purge`) the program and data. |

## Install

```bash
./install.sh
```

This:
- copies the program to `~/.local/share/claude-usage/` (code + venv),
- keeps mutable data (`usage.db`, logs) in `~/.local/state/claude-usage/`,
- schedules the ingest job (every 30 minutes) via launchd -- launchd polls
  `ingest.py --every-minutes 30` each minute and ingest runs only when due, so
  the dashboard's refresh button (top right, beside the countdown) resets the
  timer,
- installs a `claude-usage` command at `~/.local/bin/claude-usage`,
- optionally raises Claude Code's `cleanupPeriodDays` so more history survives.

If `~/.local/bin` isn't on your `PATH`, the installer prints how to add it (or
set an alias).

## Usage

```bash
claude-usage            # start the server (if needed) and open the browser
claude-usage --status   # is the dashboard running?
claude-usage --stop     # stop the dashboard server
claude-usage --update   # pull latest code and reinstall
claude-usage --help
```

The server is a persistent local process; it keeps running until you `--stop`
it, uninstall, or reboot.

## Updates

`claude-usage --update` pulls the latest code from the source checkout you
installed from (recorded at install time) and re-runs `install.sh`, which:
- copies the new code into the install dir,
- syncs dependencies from the pinned `requirements.txt` (so bumped packages are
  actually picked up),
- restarts the ingest job and stops any running dashboard so it reloads.

Your `usage.db` and logs in the data dir are left untouched. If you'd rather do
it by hand: `git pull` in your checkout, then `./install.sh`.

The installer tracks the exact set of shipped files (a manifest) and prunes any
left behind by a previous version that renamed or removed a file, so the install
dir never accumulates stale code.

## Development

`claude-usage` always runs the installed copy, and `--update` replaces it with
the latest upstream code. To run your checkout (any branch) instead, use the
Makefile:

```bash
make info            # venv, data dir and schema versions the targets use
make dev             # stop the installed dashboard, run this checkout's on :8501
make dev-side        # run this checkout's on :8502, next to the installed one
make dev-snapshot    # copy the live DB, migrate the copy, run the dashboard on :8502
make install         # make this checkout the installed app (no git pull)
make help            # all targets
```

- **Venv:** the dev targets use the checkout's own `.venv`, not the installed
  app's `~/.local/share/claude-usage/venv`, so a branch's dependency changes
  never reach the installed dashboard. `make venv` creates or syncs it from
  `requirements-dev.txt` (`requirements.txt` plus dev-only tools). To add or
  remove a dependency, edit `requirements.txt` and run `make venv-clean venv`.
  `make info` prints the venv path and any venv active in your shell.
- **Auto-reload:** saving `dashboard.py` or a module it imports reruns the
  open page. Changes to `requirements*.txt` or `.streamlit/config.toml` need a
  restart.
- **Data:** the dev targets read the database the scheduled ingest writes to:
  `CLAUDE_USAGE_DATA_DIR` if set, else the value in the launchd job.
- **Schema changes:** the dashboard doesn't migrate the database, so `make dev`
  refuses to start when the branch's schema is ahead of the live database. Use
  `make dev-snapshot` (or `make ingest-snapshot`): it copies the live database
  to `.dev-data/` and runs the branch's ingest and migrations on the copy. The
  installed ingest stops working on a database migrated past its version, so
  only migrate the live database by installing the branch with `make install`.
- Run `claude-usage` afterwards to go back to the installed dashboard.

### Database schema versioning

`usage.db` carries a schema version in SQLite's `PRAGMA user_version`. On every
ingest run, `init_db()` upgrades an existing DB through ordered migrations up to
the code's `SCHEMA_VERSION`; fresh DBs are created at the latest shape directly.
A DB newer than the running code is detected and refused rather than corrupted.
To evolve the schema: update `SCHEMA`, add a `_migrate_to_N()` function, register
it in `MIGRATIONS`, and bump `SCHEMA_VERSION` (see the comments in `ingest.py`).

### Pricing

Costs are estimates at Claude API list prices, computed per turn from the token
counts in the transcripts. The rates live in `PRICING_HISTORY` in `ingest.py`:
input, output and cache-read rates per model, with the date each took effect.
Cache writes are 1.25x input (5-minute TTL) or 2x (1 hour). Haiku 5.5's
higher rate for prompts over 100K tokens, fast mode (2x) and US data residency
(`inference_geo = us`, 1.1x on every token type) are applied per turn.

A model missing from the table is stored without a cost. Ingest logs a warning
naming it, and the dashboard shows how many turns its total leaves out. After
adding or correcting a price, run `ingest.py --reprice` to recompute every
stored row; no transcripts are re-read. Schema v5 did this once, to fix rows
that priced Opus 5.5 as Opus 5 and charged every cache read at 0.1x input.
Schema v6 filled `inference_geo` from the transcripts still on disk and
repriced again.

Price history only starts on 2026-12-21. Every current entry applies to all
earlier turns as well, so if Anthropic changed a price before that date, older
turns are costed at today's rate, and `--reprice` keeps it that way. Treat
historical totals as estimates at current prices.

The totals won't match the Claude Console exactly. The Console covers
everything billed to the API key, counts days in UTC, and applies any
discounts. It also bills requests Claude Code makes that never reach the
transcript, such as compaction summaries, session titles and small Haiku helper
calls. Compared with a Console export for 2026-11-22 to 2026-12-21, the
dashboard came out about 4% lower for that reason.

## The "Tools" tab

Transcripts don't bill tool calls separately -- a tool's result is paid for as
input on the turns that follow it -- so tool cost is estimated:

- **Cost & context by tool** (`tool_calls` table, one row per call): each call's
  estimated cost = writing its input (output tokens on the issuing turn) + the
  cache write of its result on the next turn + re-reading that result from cache
  on every later turn in the same context until a compaction (`context_resets`).
  Token counts are estimated from result size (chars / 4). Recomputed after every
  ingest, since re-read cost grows while a session continues. Grouped by tool,
  MCP server, or built-in vs MCP, with a cost/tokens toggle.
- **Turns attributed to skills & MCP tools** (`usage_events.attribution_*`):
  Claude Code tags a turn with the active skill, or the MCP tool whose result it
  was reading. Only recent Claude Code versions record this, and a turn's cost
  includes re-reading the whole context, so treat these totals as relative, not
  marginal.

The same tool stats appear per PR in the PRs tab's lookup, and the Overview cost
chart overlays estimated tool cost as a dashed line.

These came with schema v2 (tool calls, attribution) and v3 (cost estimates,
compaction points); each migration rewinds ingest's per-file offsets so the next
run backfills from existing transcripts.

## The "Ask" tab

Answers questions by letting Claude run read-only SQL against `usage.db`. Two
backends, picked automatically:

- **Anthropic API** (preferred) -- used when `ANTHROPIC_API_KEY` is set. Calls the
  real Claude API (small cost, not logged in `usage.db`).
- **Claude Code login** (fallback) -- with no key, it shells out to the `claude`
  CLI (`claude -p`) using whatever that CLI is logged in with, e.g. a Claude
  Enterprise seat. The CLI is sandboxed to a single read-only `run_sql` tool
  (served by `ask_mcp_server.py`; all built-in tools disabled) and runs with
  `--no-session-persistence`, so Ask's own turns don't end up in your usage
  history. `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN` are stripped from its
  environment so it can't silently bill a key instead. The tab checks
  `claude auth status` first and shows a specific error (CLI missing, not
  logged in, login rejected, model unavailable, usage limit, timeout, tool
  server failed) rather than a generic failure. Slower than the API since each
  question starts a CLI process, which is why the tab suggests setting a key.

## Configuration

- `CLAUDE_USAGE_DATA_DIR` — override where `usage.db` and logs live.
- `CLAUDE_USAGE_INSTALL_DIR` — override where the program is installed.
- `CLAUDE_USAGE_CONFIG_DIRS` — extra Claude Code config dirs to ingest,
  colon-separated (see below).

Both default per the resolution described in `install.sh`; a pre-existing
`~/.claude-usage/usage.db` is detected and reused (and migrated on reinstall).

## Multiple accounts

Claude Code keeps its config, login and transcripts in `CLAUDE_CONFIG_DIR`
(default `~/.claude`). If you run more than one account by pointing that at
separate dirs, ingest reads all of them and tags each row with an account:

| Config dir | Account |
|------------|---------|
| `~/.claude` | `default` |
| `~/.claude-<name>` | `<name>` |
| `$CLAUDE_CONFIG_DIR` or a dir in `CLAUDE_USAGE_CONFIG_DIRS` | its folder name |

A dir is only picked up if it has a `projects/` folder. The scheduled job runs
without your shell's environment, so a dir outside `~/.claude-*` has to be
set in `CLAUDE_USAGE_CONFIG_DIRS` when you run `install.sh` (or
`claude-usage --update`) to be ingested on schedule. With more
than one account, the dashboard adds an account filter and a "Cost by account"
chart. `cleanupPeriodDays` is per config dir, so set it in each one's
`settings.json`.

## Uninstall

```bash
./uninstall.sh            # remove job + command, keep program and data
./uninstall.sh --purge    # also delete the program and your usage history
```
