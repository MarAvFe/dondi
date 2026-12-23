# ADR-005 (D5): Language, framework and database

- Status: accepted
- Covers: all IDs
- Decided by maintainer: Django. Database: any (SQLite, PostgreSQL or MongoDB were all acceptable). The lead engineer chose SQLite. (2026-12-04)

## Decision

Python + Django, **SQLite** (WAL mode) instead of PostgreSQL + PostGIS. Reasons: one container instead of three; no GDAL/GEOS system libraries for development; the geometry at family scale (point in polygon, distance) is a few lines of plain Python. The Django ORM keeps a later move to PostgreSQL cheap. Containers: `app` and `worker` (same image). No database container.

## Context

- The maintainer's other services and tools use Python with uv, ruff and pytest.
- The server needs: user accounts, sessions, CSRF, forms for shares, places and rules, a map, spatial
  queries, scheduled jobs.
- The target is a small home server that also runs other services.

## Options

| | A. Django + GeoDjango + PostGIS | B. FastAPI + SQLAlchemy/GeoAlchemy + PostGIS | C. Go + SQLite/SpatiaLite | D. PocketBase (Go, SQLite) + JS hooks |
|---|---|---|---|---|
| Fit with the maintainer's tools | Python | Python | Go: no other project | Go and JS: little use |
| Accounts, sessions, CSRF, password hashing | Built in | Write or add libraries | Write | Built in |
| Admin pages | Built in | None | None | Built in |
| Spatial fields and queries | Built in (GeoDjango) | GeoAlchemy | SpatiaLite, weaker | None |
| Migrations | Built in | Alembic | Write | Built in |
| Containers | App, worker, database | App, worker, database | 1 binary | 1 binary |
| Amount of new code | Least | More (auth, forms) | Most | Little for CRUD, much for spatial and jobs |

## Recommendation

**A: Python 3.12+, Django (current LTS) with GeoDjango, PostgreSQL + PostGIS.**

- The security-heavy parts (login, sessions, CSRF, password hashing) are platform code, not new code.
- Dashboard: Django templates + htmx. Map: MapLibre GL JS. All static files are local. No CDN.
- Jobs: one `worker` process (same image) runs a loop each 60 s for timed rules, gaps, rollups and the purge.
  A PostgreSQL advisory lock keeps one worker active.
- Tooling: uv, ruff (format, then check; rule set with `S`), pytest, pytest-django, mypy on `tracker/domain/`.

### Containers and why

| Container | Why it must exist |
|---|---|
| `app` | Receives points, serves the dashboard and API |
| `worker` | Timed rules cannot run inside web requests. Same image, so no new technology |
| `db` | PostGIS. A separate instance from any other PostgreSQL on the host, so updates and backups stay separate |

ntfy is not in this compose file (ADR-007). No broker (ADR-004). No Redis: the database is enough at this size.

## Assumptions

| ID | Assumption | Cheapest test |
|---|---|---|
| A11 | App + worker + PostGIS use less than 1 GB RAM on the host | Run M1 on the host 24 h; read the container memory in Grafana |
