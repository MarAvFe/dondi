# Plan

Each milestone ends in a working state: `./selftest.sh` passes. Each task names the IDs it covers. Each commit
names the IDs at the end of the subject: "Store each OwnTracks point once per device and time (DAT-01)".

## Overview

| Milestone | Release | Result | Status |
|---|---|---|---|
| M1 | v1 | A phone sends points. The server keeps them. A map shows them | built, local tests pass |
| M2 | v1 | More users join. Shares, users in the phone app, QR setup | built, local tests pass |
| M3 | v1 | Places and alerts: arrive, leave, safe zone, battery, gaps | built, local tests pass |
| M4 | v1 | Operation: container image, first API, backups, setup guide | built, local tests pass |
| M4b | v1 | Pilot requests: people page, heatmap, hide a point, move mode | built, local tests pass |
| M4c | v1 | Rides that start and end without user action, with a type from the speed | built, local tests pass |
| Pilot | — | One phone on the real host for 7 days; then the group joins (parallel to the commercial service) | needs the maintainer |
| M5 | v2 | Stays, visits, rides, driving reports, speed alerts | planned |
| M6 | v2 | Statistics, heatmaps, aggregates, export, delete | planned |
| M7 | v2 | Integrations: HA, webhooks, OsmAnd, imports, proximity, late arrival, Street View link | planned |

## M1 — smallest useful slice

Scope: LOC-01 (01.1–01.3), LOC-02, LOC-03 (03.1, 03.2), DEV-01, COM-02 (02.1), ACC-01, ACC-02, DAT-01, DAT-02,
DAT-03, OPS-01, OPS-05, OPS-06.

| Task | Does | IDs |
|---|---|---|
| T1.01 | Django project, uv, ruff, pytest; `selftest.sh` runs format, lint, tests, docs and egress checks | OPS-06 |
| T1.02 | Fixtures: synthetic OwnTracks payloads built from the Android source shapes. Real captures replace them in the pilot (C-6) | A13 |
| T1.03 | Models: user, subject, device, point, ingest reject. SQLite in `DATA_DIR`, WAL mode | DAT-01, OPS-01 |
| T1.04 | `POST /pub`: auth, header check, parse, validate, store, flags, response | ACC-02, DAT-01, DAT-02, DAT-03, COM-02 |
| T1.05 | Login (Argon2, rate limit). Users made by the admin | ACC-01 |
| T1.06 | Map page: latest point, age, speed, direction, battery; refresh each 10 s; route for a date range | LOC-01, LOC-02, LOC-03, DEV-01 |
| T1.07 | Local map: PMTiles extract, MapLibre, fonts; CSP `default-src 'self'` | ADR-008 |
| T1.08 | `tools/replay.py`: send a fixture day through `POST /pub` | DAT-01, DAT-02, DAT-03 |

## M2 — users and control

Scope: CTL-01, CTL-02, CTL-03, CTL-04, CTL-05, LOC-01 (01.4), ACC-03, COM-01, COM-02 (02.2).

| Task | Does | IDs |
|---|---|---|
| T2.01 | Share model and `visible_subjects()` | CTL-01 |
| T2.02 | Denial matrix test over every URL route (C-1) | CTL-01 |
| T2.03 | Share pages: make, time limit, stop, "who sees me" | CTL-02, CTL-03, CTL-04 |
| T2.04 | Read log and the owner's page | CTL-05 |
| T2.05 | POST response: cards and latest locations of visible subjects | LOC-01 |
| T2.06 | Device page with the QR code | ACC-03 |
| T2.07 | Contact links | COM-01 |
| T2.08 | Pending commands; "ask for location now" | COM-02 |

## M3 — places and alerts

Scope: LOC-05, LOC-07, DEV-02, DEV-03.

| Task | Does | IDs |
|---|---|---|
| T3.01 | Places: circle and polygon drawing; phone places wait for approval | LOC-07 |
| T3.02 | `clearWaypoints` + `setWaypoints` push; transitions matched by `wtst` | LOC-05 |
| T3.03 | Domain: hysteresis; late and implausible points | LOC-05, LOC-07, DAT-02, DAT-03 |
| T3.04 | Rule pages; `alerts` share check at fire time | LOC-05, LOC-07 |
| T3.05 | Delivery: in-app transitions, self-hosted ntfy, dashboard list | ADR-007 |
| T3.06 | Battery rule | DEV-02 |
| T3.07 | Worker: gaps, daily `status` request, reminder with the cause | DEV-03 |

## M4 — operation

Scope: API-01 (latest), OPS-02, OPS-03, OPS-04.

| Task | Does | IDs |
|---|---|---|
| T4.01 | Dockerfile and compose: `app` + `worker`, hardened, `127.0.0.1` only | OPS-05 |
| T4.02 | API tokens; `GET /api/v1/subjects`, `GET /api/v1/subjects/{id}/latest` | API-01 |
| T4.03 | `tools/backup.sh`: SQLite online backup + restic; `tools/restore_test.sh` | OPS-02, OPS-03 |
| T4.04 | Admin status page: gaps per phone, last backup, last restore test | OPS-04 |
| T4.05 | Setup guide in [deployment.md](deployment.md) | OPS-01 |

## M4b — pilot requests

Scope: ACC-06, DAT-06, LOC-04 (04.1), DRV-07, PRV-01, PRV-02, PRV-03.

| Task | Does | IDs |
|---|---|---|
| T4b.01 | "Personas" page: make users, make a phone for a user, move an own phone with its points | ACC-06 |
| T4b.02 | Hide and show one point; the route, heatmap and latest location skip hidden points | DAT-06 |
| T4b.03 | Heatmap of time spent on the history page, from raw points | LOC-04 |
| T4b.04 | Password page shown once; admin reset with a read-log entry; own password change | ACC-06 |
| T4b.05 | Automatic move mode: `setConfiguration` with `monitoring` only | DRV-07 |
| T4b.06 | Privacy zones: a place kind; no point stored inside; border points on entry and exit | PRV-01 |
| T4b.07 | Zone size cap; hide stored points inside a zone (flag, reversible); zone shown as a heat area to other users | PRV-01, PRV-02, PRV-03 |

## M4c — rides without user action

Scope: DRV-08, DRV-04 (04.1–04.4), DRV-05 (05.2), DRV-07 (07.5, 07.6), DEV-04, LOC-03.5, LOC-12. Requested by the maintainer on 2026-12-07.
The rest of M5 (stays, reports, speed alerts, merge and split) stays in v2.

| Task | Does | IDs |
|---|---|---|
| T4c.01 | `tracker/rides.py`: rides from the points of a subject; one pure function | DRV-08 |
| T4c.02 | The worker finds rides each tick; the first tick reads the whole history | DRV-08.1 |
| T4c.03 | The type from the average moving speed; "driver" or "passenger" from the profile | DRV-04.2, DRV-04.3 |
| T4c.04 | The history lists the rides; a click shows A and B; the owner changes the type | DRV-04.4, DRV-08.5 |
| T4c.06 | "Teléfonos": rename a phone; the OwnTracks device ID does not change | DEV-04 |
| T4c.07 | History range buttons (1 month default, 1 week, 1 day, custom) | LOC-03.5 |
| T4c.08 | Suggested places from stops between rides | LOC-12 |
| T4c.05 | "Teléfonos": a switch for move mode and the time between points in move mode, per phone | DRV-07.5, DRV-07.6 |

Assumption A18: a still phone in significant mode sends a point each 15 min or less, so a ride ends.
Cheapest test: the first days of pilot history (done: each ride ended).

## M4d — look

Scope: ACC-07, DEV-05, DRV-08.6, plus the new look in docs/ui-style.md. Requested by the maintainer on 2026-12-10.

| Task | Does | IDs |
|---|---|---|
| T4d.01 | Soft brutalist look on every page; map panel and tab bar on phones | — |
| T4d.02 | "Tema oscuro" switch on the profile page; the browser keeps it | ACC-07 |
| T4d.03 | "Reloj de 24 horas" switch on the profile page | ACC-07.3 |
| T4d.04 | Delete a revoked phone with no data; revoked phones in a closed group | DEV-05 |
| T4d.05 | Rides by day, as rows a user can tap; details with top speed; type as an icon | DRV-08.6 |
| T4d.06 | Route gaps as thin broken lines; route dots from zoom 16 | LOC-03.7 |
| T4d.07 | History summary first, all points after it; compressed route response | LOC-03.8 |
| T4d.08 | History loads on each filter change, without the "Ver" button | LOC-03.9 |

Assumption A19: the phone applies `moveModeLocatorInterval` and `pegLocatorFastestIntervalToInterval` from a
`setConfiguration` command. Source: OwnTracks Android `BackgroundService.kt` at 4d33822b. Cheapest test: set 10 s
for the pilot phone, then count the points of the next ride in move mode.

## Pilot (needs the maintainer)

1. Deploy on the host. One phone, 7 days. Capture real payloads into the git-ignored `tests/fixtures/raw/` (A13).
2. Replace synthetic fixtures with shifted real ones (C-6, C-11).
3. The group joins. The commercial service keeps running (ADR-001).

## M5 — rides and driving (v2)

Scope: DRV-01, DRV-02, DRV-03, DRV-04 (04.5, 04.6), DRV-05, DRV-06, LOC-03 (03.3, 03.4).
Stay finder (default 15 min within 100 m, per-user values), ride builder, merge and split of rides, ride pages,
bulk vehicle type, speed rule, driving summary and report. Test A15 first.

## M6 — statistics (v2)

Scope: STA-01, STA-02, STA-03, STA-04, STA-05, STA-06, STA-07, STA-08, STA-09, LOC-04 (04.2), DAT-05, ACC-04, ACC-05,
CTL-06. Daily rollups, heat cells, statistics pages with period comparison, heatmap layer, export, delete,
approximate shares.

## M7 — integrations (v2)

Scope: LOC-06, LOC-08, LOC-09, LOC-10, LOC-11, API-01 (history and statistics), API-02, API-03, API-04, API-05.

## Later

LATER-01 to LATER-07, COM-03, CTL-07 and DAT-04. Start the custom phone app only after the gate in ADR-001.

## Assumptions register

| ID | Assumption | Cheapest test | Blocks | Status |
|---|---|---|---|---|
| A1 | OwnTracks and the commercial app run together on one phone | 1 phone, 7 days | Pilot | untested |
| A2 | OwnTracks HTTP through Tailscale Always-on VPN has < 2 gaps per week | 1 phone, 7 days | Pilot | untested |
| A3 | Tailscale battery cost is acceptable | Same test, battery screen | Pilot | untested |
| A5 | `tailscale serve` works from the host's Tailscale | Serve a test port; open it from another tailnet device | Pilot | untested |
| A7 | The phone app removes a subject after a share stops | Stop a share; watch the receiver's app for 1 day | Pilot | source says no (topic `NOKEY`) |
| A8 | A stationary phone posts each 15 min | Phone on a desk 2 h | Pilot | source says yes (F5) |
| A11 | The stack uses < 512 MB RAM | 24 h on the host | Pilot | untested |
| A12 | Self-hosted ntfy without FCM delivers in < 30 s with acceptable battery | 1 phone, 3 days | Pilot | untested |
| A13 | Real Android payloads match research §3 | Capture 1 day | Pilot | source read, not captured |
| A14 | Pushed waypoints become phone regions; transitions return `wtst` = pushed `tst` | Push 1 place; walk out and in | Pilot | untested |
| A15 | Significant mode gives ≥ 1 point per 60 s while driving | 1 week of normal driving | M5 | source says yes (interval 60 s) |
| A17 | A phone in move mode still posts when it stands still, so it can receive the command back to significant mode | Park 10 min in move mode; watch the server log | DRV-07 | source not read |
| A16 | The current Google Timeline phone export has a usable format | Export a sample | M7 | untested |

## Test approach

| Level | What | Where |
|---|---|---|
| Domain | Distance, areas, hysteresis, units. No database | `tests/test_domain.py` |
| Protocol | Fixtures through the real view; response shape | `tests/test_owntracks.py` |
| Access | Denial matrix over every route (C-1) | `tests/access/` |
| Rules | Point sequences through `/pub`; alerts expected | `tests/test_rules.py` |
| Web | Dashboard flows, tokens, tiles, metrics | `tests/test_web.py` |
| Browser | Playwright screenshots; fails on console errors and outside requests | `tools/screenshot.mjs` (on demand) |
| Docs | `tools/check_docs.py` | every run |

Test names carry the criterion ID: `test_LOC_05_2_one_alert_per_crossing`.
