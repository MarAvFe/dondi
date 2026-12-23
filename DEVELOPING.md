# Developing dondi

Django 6 + SQLite, plain-Python geometry, MapLibre with a local PMTiles file. Python ≥ 3.12, managed by `uv`.

## Commands

| Command | Does |
|---|---|
| `uv sync` | Install dependencies |
| `./selftest.sh` | ruff format check, ruff check, pytest, migration drift, docs check, egress check, fixture check, shell syntax, secret scan. Must print `SELFTEST PASS` |
| `DJANGO_DEBUG=1 uv run python manage.py migrate` | Make the local database in `./data` (set `DATA_DIR` to put it elsewhere) |
| `DJANGO_DEBUG=1 uv run python manage.py seed_demo` | Empty database only: users `ana` and `beto`, a synthetic day, places, shares, a rule. Prints the password |
| `DJANGO_DEBUG=1 uv run python manage.py runserver 127.0.0.1:8470` | Dev server |
| `uv run python manage.py run_worker [--once]` | Gaps, reminders, push delivery |
| `python3 tools/replay.py <fixture> --user ana --secret <s>` | Send a fixture day through `POST /pub`, times moved to now |
| `NODE_PATH=$(npm root -g) node tools/screenshot.mjs <url> <user> <pw> <dir>` | Playwright screenshots of every page at phone and wide sizes (the user must be staff); exit 1 on console errors, failed requests or outside requests |
| `docker compose up -d --build` | `app` on `127.0.0.1:8470` and `worker`, read-only, no capabilities |
| `tools/backup.sh`, `tools/restore_test.sh` | SQLite online backup (+ restic); restore check |
| `tools/get_map.sh [YYYYMMDD]` | Download the base map once (needs `pmtiles` CLI). Run by hand |
| `python3 tools/anonymize_fixture.py <raw> <out>` | Move a real capture into the fake area before committing it |

## Layout

| Path | Holds |
|---|---|
| `config/` | Settings (all from `.env`), URLs, WSGI |
| `tracker/domain.py` | Pure geometry and rule state: distances, areas, hysteresis, implausible jumps |
| `tracker/owntracks.py` | `POST /pub` handling and the response array (cards, friends, transitions, waypoints, cmds) |
| `tracker/access.py` | The only read path for other people's data, plus the read log |
| `tracker/rules.py` | Rule evaluation, alert texts, gaps and reminders |
| `tracker/delivery.py` | The only outbound HTTP: the operator's ntfy |
| `tracker/views.py` | Dashboard, map JSON, tiles, API, metrics |
| `tracker/static/tracker/app.js` | Map pages (ES module); vendored MapLibre, pmtiles, basemaps, fonts, sprites in `vendor/` |
| `tests/` | `test_domain`, `test_owntracks`, `test_rules`, `test_web`, `access/` (denial matrix, C-1) |
| `tests/fixtures/` | Synthetic Android-shaped day in the fake area; `raw/` is git-ignored |
| `docs/` | Research, requirements, ADRs, architecture, data model, contracts, plan, decisions, deployment |
| `CONSTRAINTS.md` | The checked bar |
| `.claude/` | Agents (orchestrator, thinker, coder, reviewer) and skills (`ste-docs`, `privacy-guard`) |

## Notes

- Tests name the criterion they prove: `test_LOC_05_2_...`. Every route must be in the denial matrix.
- The dashboard locale is Spanish: never render floats into JSON from a template.
- Without `DATA_DIR/map.pmtiles` the maps use a plain background; nothing else changes.

## Release

Changes collect under `[Unreleased]` in `CHANGELOG.md`. A version is cut only when the maintainer asks.
