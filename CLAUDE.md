# dondi

Project facts the code can't show. Build order and tasks live in `docs/plan.md`.

## What it is for

A self-hosted location server for one family or small group. Phones run the OwnTracks Android app (HTTP mode)
over Tailscale. The server keeps the data, draws the map, evaluates places and alerts, and serves a small API.
Adults only, Android first. Success: the ADR-001 gate holds for 30 days, in parallel with the commercial service.

Status: M1–M4 built and tested locally with synthetic data. Next: the pilot on the real host (needs the maintainer).

## Non-negotiables

- **Default deny.** A user sees no data of a subject without a share from its owner. Every read of another person's
  data goes through `tracker/access.py` (`visible_subject_ids()`). The admin gets no bypass; location models stay
  out of `/admin/`. (CTL-01.3, C-1)
- **Coordinates never enter git.** The database lives in `DATA_DIR`; committed fixtures sit in the fake area (C-11).
- **No third-party calls, telemetry, analytics SDK or CDN.** The only outbound HTTP is `tracker/delivery.py` to the
  operator's own ntfy. Never the public ntfy.sh. Self-hosted telemetry may come later, off by default. (P-2, C-2–C-4)
- **Tailnet only.** Bind to `127.0.0.1:8470`; `tailscale serve` publishes it. Phone-to-port ACLs are host security,
  outside this repo.
- **Stop and ask before anything irreversible:** first real-data run, migration on real data, public port, any
  deletion of points or backups.
- **GeoPulse code: never read or copy** (BSL/AGPL). Traccar (Apache-2.0) and OwnTracks (EPL-1.0) may be read; name
  the licence when an idea or code comes from them.
- **Requirement IDs everywhere:** test names (`test_LOC_05_2_...`), design notes, commit subjects.
- **Requirement and design docs follow ASD-STE100** (skill `ste-docs`, words in `docs/glossary.md`). Say "ride",
  "statistics", "function"; never "trip", "insights", "feature".
- **Protocol fixtures are synthetic until the pilot** (shapes from the Android source). Real captures go to the
  git-ignored `tests/fixtures/raw/`, then `tools/anonymize_fixture.py` moves them into the fake area (C-6, C-11).

## Commands

- Check everything: `./selftest.sh` → must print `SELFTEST PASS` (format, lint, tests, migrations, docs, egress,
  fixtures, secrets).
- Tests only: `uv run pytest`. Format, then lint: `uv run ruff format . && uv run ruff check .`
- Dev server: `DJANGO_DEBUG=1 uv run python manage.py migrate && DJANGO_DEBUG=1 uv run python manage.py seed_demo`,
  then `DJANGO_DEBUG=1 uv run python manage.py runserver 127.0.0.1:8470`.
- Stack: `docker compose up -d --build` (needs `.env`). Worker: `manage.py run_worker`.
- Replay a day over HTTP: `python3 tools/replay.py tests/fixtures/synthetic_android_day.json --user ana --secret …`
- Screenshots: `NODE_PATH=$(npm root -g) node tools/screenshot.mjs <url> <staff-user> <password> <out-dir>` (every page, phone and wide; `THEME=dark` for the dark look).
- Unset `VIRTUAL_ENV` first if another project's venv is active (`selftest.sh` does it).

## Working here

- Flow: `orchestrator` → `thinker` (design notes) → `coder` (one task, ponytail rules) → `reviewer` (IDs,
  constraints, denial matrix). Agents are in `.claude/agents/`.
- Use the global `doubt` skill before deploy steps and before any claim about the OwnTracks or Traccar protocols
  that a fixture has not proven.
- Use `privacy-guard` before you finish any change to `CONSTRAINTS.md`, `tests/access/`, `tools/check_*.py`,
  `selftest.sh` or `tracker/access.py`.
- A new URL route needs a row in `tests/access/test_denial_matrix.py`; the test fails without it.
- Decisions: small ones in `docs/DECISIONS.md` (reading taken — reason — how to change); big ones as ADRs.
- User-facing text: Costa Rican Spanish, usted form. Everything internal: English. The locale prints `9,955`:
  build JSON in Python, never from floats in a template.
- `CHANGELOG.md` `[Unreleased]`; release only when the maintainer asks.
