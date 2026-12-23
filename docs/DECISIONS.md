# Decisions

Format: reading taken — reason — how to change. Large decisions are ADRs in [decisions/](decisions/README.md).

## Setup (2026-12-04)

- **Folder `~/tracklytics`** (2026-12-04; later `dondi`) — the maintainer chose the name — rename the folder and `APP_NAME`.
- **Branch `main`, MIT licence; the public repository starts from one commit** — the early history held details of a private setup — none.
- **ADR recommendations are the working design in `architecture.md`, `data-model.md` and `plan.md`** — the maintainer said "don't stop for my approval"; the "Decided by the maintainer" fields stay empty — when an answer differs, change the ADR and these three files in one commit.
- **Agents and skills were created, not only proposed** — same instruction; they are text files — delete `.claude/agents/` or `.claude/skills/` to undo.
- **Ponytail rules vendored into the `coder` agent; plugin hooks not installed** — pinned and reviewable; hooks would run in every project — install the plugin with `/plugin` if wanted, and delete the copied block.

## Requirements (2026-12-04)

- **"Ride" means movement between two stays by any means, walking too** — one word per thing; statistics filter by vehicle type — narrow the glossary entry and DRV-04.2.
- **DRV-04 types: driver, passenger, motorcycle, on foot, other, unknown** — the server must label walks and buses; "unknown" keeps untagged rides out of driving statistics — edit DRV-04.1.
- **Safe zones can be circles too (LOC-07)** — the phone app supports circles only, and one area type keeps one query path — restrict the drawing tool to polygons.
- **LOC-09 is a link to Street View, not an embedded view** — an embed calls Google on each view (P-2) — ADR-008.
- **COM-03 became "examine and record in ADR-010" (v2)** — Traccar Client, the obvious SOS source, ships Firebase Analytics and Crashlytics — accept a telemetry exception in ADR-010, or build an F-Droid-style build without Firebase.
- **New ID families ACC, DAT, OPS and IDs CTL-04 to CTL-07** — gaps: login, device credentials, onboarding, duplicates, late points, encryption, backups, transparency — remove an ID and its plan lines.
- **CTL-03: the receiver's phone app can keep the last point after a share stops** — Android gives HTTP `clear` messages the topic `NOKEY` (source `4e99d4c`), so a clear cannot target one user — test A7; if a fix exists, tighten CTL-03.
- **Numbers: late = 10 min, gap = 45 min, hysteresis = 2 points, implausible = 300 km/h, route accuracy = 100 m, speed accuracy = 50 m, stay = 100 m for 5 min** — common values; 45 min = 3 Android pings (F5) — constants in `tracker/domain/settings.py` (M1), each with its reason.
- **Home arrival = start of the last home visit that starts before 04:00 next day; departure = end of the first home visit that ends after 04:00** — late nights count for the day before — edit STA-02.1, STA-03.1.
- **Committed fixtures use shifted coordinates; raw captures stay out of git** — a capture holds the home location, and a private repo can become public — keep raw captures in another private store if they must be shared.
- **Drop `SSID` and `BSSID` at receive** — Wi-Fi names and access point IDs locate a home without GPS (P-3) — remove the drop and add columns.
- **Dashboard text in Costa Rican Spanish, usted form** — usted is polite for relatives of every age — change templates (one strings file).

## Design (2026-12-04)

- **`POST /pub` path** — the Recorder path; existing app setups and guides work — change the URL in the QR code.
- **Malformed but authenticated messages get 200** — the app retries a failed location up to 100,000 times (F7) — return 400 and accept the retry storm.
- **A group place (for example "Casa") shares the area, never locations** — sharing a place must not leak who is there — none; this is a privacy rule.
- **The admin cannot see locations through the app** — default deny (P-1); the operator can still read the database, and the family guide says so — add an explicit share instead.
- **The server never sends `setConfiguration`** — phones keep `remoteConfiguration` off; a hijacked server could otherwise redirect phones — none planned. **Changed 2026-12-05:** see "Move mode" below.
- **Port `127.0.0.1:8470`** — not a common default; check `ss -ltn` before the first start — change in `compose.yaml`.
- **Polygons push their bounding circle to phones** — OwnTracks regions are circles; the server is the source of truth — set `push_to_phones` off per place.

## Maintainer answers and build calls (2026-12-04)

- **Name `dondi`** (2026-12-06) — the maintainer's pick, replacing `tracklytics`: Costa Rican speech for "¿dónde andan?"; no clash with the Android analytics library — to change: the `APP_NAME` setting, README title, `pyproject.toml`, `compose.yaml` image, DB file `dondi.sqlite3`, backup prefix `dondi-`, metric prefix `dondi_`, and the folder.
- **(Superseded) Working name `tracklytics`** — the maintainer's choice; note that `orhanobut/tracklytics` (427 stars) is an Android *analytics* library, an odd echo for a privacy tool; other ideas: `querencia`, `rastro`, `huella`, `nido` — the name is the `APP_NAME` setting, the README title and the folder; the Python package is `tracker`.
- **Docs are generic, without names or addresses of a real host** — the maintainer asked to depersonalize — none needed.
- **SQLite, not PostgreSQL + PostGIS** — the maintainer accepted any database; one container, no GDAL/GEOS for development, family-scale geometry is plain Python — move to PostgreSQL by changing `DATABASES`; nothing uses SQLite-only SQL.
- **No `group` table in v1** — one server serves one group — add the table and a membership filter in `visible_subjects()`.
- **Synthetic OwnTracks fixtures until the pilot** — no phone is connected to this machine; they follow the Android source (`4e99d4c`) shapes — the pilot replaces them with shifted real captures (C-6 stays a goal until then).
- **Device secrets and API tokens use SHA-256; user passwords use Argon2** — secrets are 32 random bytes, so a slow hash adds cost and no safety — switch `tracker/tokens.py` to `make_password`.
- **Cards carry names only, no faces** — faces need an image library (Pillow) for one small function — add Pillow and a resize step.
- **A phone gets the places of its user plus the places in enabled rules that watch its user** — phone regions make the phone post at once at a crossing (`t=c`), so alerts are faster; the watched user already gave an `alerts` share — limit the list in `tracker/owntracks.py`.
- **Alert channels: in-app transitions for arrive/leave/outside, ntfy if configured, dashboard always; battery and gap reminders have no in-app form** — OwnTracks has no message type for them — none until a custom app.
- **Rides: default stay is 15 min within 100 m, per user, plus merge and split after the ride (DRV-05, DRV-06)** — traffic stops of 10 min must not cut a ride — change the defaults in the profile model.
- **COM-03 (SOS) and DAT-04 (purge) moved to later** — not core until the app passes resilience tests; points are kept forever — move the IDs back to v2.
- **Telemetry rule kept as: no third-party telemetry; self-hosted telemetry later, off by default** — the maintainer's prompt (§3) had "No third-party telemetry. No analytics SDKs"; the maintainer is open to self-hosted telemetry later — edit P-2.

## Build calls (2026-12-04)

- **Fake area for fixtures: lat 9.925–9.995, lon −84.11 to −84.02 (around Tibás)** — synthetic and shifted points need one fixed, checkable box — change `FAKE_BOX` in `tools/check_fixtures.py` and re-run `tools/anonymize_fixture.py` on committed fixtures.
- **C-2 allow list: `wa.me` (a link the user taps), `localhost`, `127.0.0.1`, `*.example`; vendored libraries are not scanned** — vendor files hold licence URLs in comments; the CSP (`connect-src 'self'`) and `tools/screenshot.mjs` (exit 1 on any outside request) guard them at run time — remove a host from `ALLOWED_HOSTS` in `tools/check_egress.py`.
- **Ruff E501 off** — `ruff format` already sets code line length; long comments and URLs read better whole — remove `"E501"` from `pyproject.toml`.
- **Malformed but authenticated messages get the usual response array, not `[]`** — the phone still gets its friends and commands; the contract now says so — return `[]` in `tracker/owntracks.handle`.
- **Unknown `_type` values are rejected and logged; the documented ignored types are not** — a new app message type shows up in `ingest_reject` instead of vanishing — edit `IGNORED_TYPES`.
- **The page asks for the map file only when it exists (`HAS_MAP`)** — no 404 noise in the console — none needed.
- **Containers run as the host user (`APP_UID`/`APP_GID`), `HOME=/tmp`** — files in the data folder stay the owner's; gunicorn needs a writable home for its control socket on a read-only root — set another UID in `.env`.
- **`/metrics` needs a staff user's API token, totals only** — behind `tailscale serve` every request comes from 127.0.0.1, so "localhost only" proves nothing — none planned.
- **`seed_demo` refuses a database with any user** — demo data must never mix with real data — none.
- **No mypy yet** — the earlier plan listed it; pytest and the Django checks cover the code today — add `mypy` to the dev group and `selftest.sh`.
- **Superseded:** the plan's `./selftest.sh --stack` option; the compose run is checked by hand (`docker compose up`, `/healthz`, `tools/backup.sh`, `tools/restore_test.sh`) — add the flag when CI exists.

## Pilot requests (2026-12-05)

- **Hiding a point is a flag (`HIDDEN`), not a delete** — the maintainer prefers undo to loss; hidden points still count for the jump check — delete rows in `tracker/history.py` instead.
- **Only the owner hides points; a history share only reads** — a sharer must not edit someone else's history — allow it in `point_action`.
- **Heat weight = time until the next point, capped at 15 min** — a still phone reports each 15 min, so long stays count fully and gaps do not count forever — change `HEAT_CAP_S`.
- **The heatmap uses raw points now (LOC-04 moved to v1); aggregates stay for M6** — points are kept forever, so raw points always exist — none.
- **"Personas" is staff-only and shows names and phone counts, never locations or phone names of others** — keeps the denial matrix unchanged for the admin — show more columns only with a matrix row for them.
- **The admin can move only phones of the admin's OWN account** — moving another person's phone to an account the admin controls would expose that person's history; the denial matrix now tries exactly that (move Ana's phone to a third account) — none; this is a privacy rule.
- **A moved phone is revoked** — its credential names the old user, so it cannot post as the new one — the new person scans a new QR code.
- **The map's person button says "Centrar"** — the maintainer asked for "center"; the dashboard text is Spanish — change the label in `app.js`.
- **Move mode (DRV-07, Q14 option A, maintainer's choice 2026-12-05): the server sends `setConfiguration` with only `monitoring`; QR codes turn "Remote configuration" on** — a point each 10 s during rides without a second app; risk accepted: a server someone takes over could send any setting, including a new server URL — set `AUTO_MOVE_MODE=0` in `.env` and turn "Remote configuration" off in each phone.
- **Move mode starts at 20 km/h (phone speed, or speed between two points at least 30 s apart) and ends after 5 min within 100 m** — faster than walking; "a few minutes stopped" in the maintainer's words; the radius of a stay — change `MOVING_KMH`, `STOP_S`, `STOP_RADIUS_M` in `tracker/modes.py`.
- **Quiet and manual modes are never changed** — the person chose them on the phone — none.
- **Passwords: a new account and an admin reset show the password once on its own page; the person can change it under Perfil** — the first version showed it in a small box at the top of a long page and the maintainer missed it — none.
- **An admin reset is written to the person's read log ("le cambió la contraseña")** — with a reset the admin can log in as that person and see their data; the person must be able to see that it happened — none; this is a privacy rule.


## Privacy zones (2026-12-06)

- **A privacy zone is a `Place` with kind `privacy` ("Zona privada")** — reuses the places editor, ownership and the map drawing; no new table or page — to change: make a `PrivacyZone` model and move the rows.
- **Reading of "record the border instead"**: nothing inside is stored. Entering stores one point on the border nearest to the *last stored point*; leaving stores one on the border nearest to the *first point outside*, then the point itself — both depend only on points outside plus the zone shape, so the border points say nothing about where inside the person was (the nearest border to the inside point would leak the direction) — to change: `privacy_edge()` in `tracker/domain.py`.
- **A point is inside when its distance to the zone is under its accuracy, capped at 100 m (`PRIVACY_MARGIN_MAX_M`)** — a vague point near the border may really be inside, and hiding too much costs less than leaking — to change: the constant.
- **Stored points inside a new zone are hidden, not deleted** (maintainer, 2026-12-06): flag `PRIVACY_HIDDEN` (64), set when the zone is made and cleared when it is deleted; the owner still sees them; other users never see them in routes, heatmaps or as the latest location. A separate flag from `HIDDEN` (DAT-06), so the owner's "show point" cannot undo a zone — to change: `tracker/privacy.py`.
- **Other users see a zone only as heat**: the time spent inside (hidden stored points, plus the time between an entry and an exit border point) is spread evenly over a grid in the zone shape. The zone shape is therefore visible to a viewer with a history share; the zone is still not in the live map or places — the maintainer's call.
- **Dashboard look: soft brutalism** (docs/ui-style.md) — the maintainer picked style A of three mockups in `docs/mockups/` on 2026-12-10 — to change: the tokens at the top of `app.css`; the mockup page shows the two other styles.
- **Only a revoked phone with no points and no transitions can be deleted** (DEV-05) — points and transitions belong to the phone (CASCADE), so deleting a phone with data would delete history — to change: give `Point.device` `SET_NULL` (a migration), then allow any revoked phone.
- **The 24-hour clock is a browser cookie, like the dark look; 12 h is the default** (ACC-07.3) — 12 h is what a Costa Rican phone shows — to change: `DT_FMT` in `app_context()` and `HOUR_CYCLE` in `app.js`.
- **Ride top speed = the higher of the phone's speeds and the speed between points ≥ 20 s apart** (`TOP_SPEED_MIN_GAP_S`) — phone speeds are samples and could read under the average; nearer pairs are GPS jitter — to change: the constant.
- **Route dots appear from zoom 16** (was 14 for a day) — further out, close dots merged into a black line, and a month of move mode covered the streets; 16 is where a user taps a dot to hide it — to change: `byZoom(15.5, 0, …)` on `route-dots`.
- **A route gap = more than 2 min AND more than 250 m between two points** (`GAP_S`, `GAP_M` in `app.js`, LOC-03.7) — the phone was still in significant mode or lost its fix, so a straight line would cut through blocks; both limits must pass, so move mode (1–60 s) and slow walks stay joined — the gap shows as a faint broken line, not nothing, so the route still says where the person went — to change: the constants, or `line-opacity` on `route-gap` to hide gaps.
- **The dark look is kept in a browser cookie, not on the account** (ACC-07) — no migration, and a phone can be dark while a computer stays light — to change: a field on `User` read in `app_context()`.
- **Dark outlines stay near black** (`--edge` in `.dark`), not light — light outlines on every card made the dark page loud; the hard shadows still show on carbon — to change: `--edge` in `.dark`.
- **Person colors come from the subject ID** (`PERSON_COLORS` in `app.js`, 6 colors) — stable with no database field; two people can share a color once there are more than 6 — to change: a color field on the subject.
- **"En <lugar>" uses only the viewer's own places** — these are the places the live page already receives, so no other user's place leaks — to change: `statusOf()` in `app.js`.
- **A place turns into a pin under 12 px from center to border on screen** (`PIN_BELOW_PX` in `app.js`) — at that size the outline is a dot and the fill is invisible; the pin is drawn at a fixed size — to change: the constant. Pins sit under the people dots, so a person at a place hides the pin's tip, not the person.
- **The history opens on the user's own person** (LOC-03.6) — the maintainer asked for "myself" first — to change: the `selected` test in `history.html`.
- **Size cap 400 m** (`PRIVACY_ZONE_MAX_M`, was 100 m until 2026-12-10): circle radius, or for a polygon the distance from its center to the farthest corner — maintainer's call; 400 m still covers a home and its block, not a whole district — to change: the constant (the places page reads it, so the form limit follows).
- **State per phone, by arrival order**: `Device.in_privacy_zone` remembers that the last point was inside. A phone that sends old points out of order may get extra border points. Accepted — rare.
- **Rules and alerts see only stored points**: a rule for a place inside a zone sees the border points, so "arrives" may never fire. The zone wins over the alert.
- **Border points have flag `PRIVACY_EDGE` (32)** and show like any point; heatmaps will show a ring of dots on the border — to change: add the flag to `NOT_SHOWN`.

## Rides without user action (2026-12-07)

- **A ride ends at the move-mode idle breakpoint: 5 min within 100 m** (the maintainer: "we have already the idle breakpoints"), not at the 15 min stay of DRV-05 — so a 6 min stop at a shop splits a ride in two; merging (DRV-06) is v2 — to change: `STOP_S` in `tracker/rides.py`.
- **A ride starts when the subject leaves the 100 m circle, not at a speed** — move mode starts only at 20 km/h, which a run at 10 km/h never reaches; leaving the circle catches every speed. A is the last point before the first moving step, so the first 100 m count — to change: `segment()` in `tracker/rides.py`.
- **Speed = average moving speed**: steps slower than 3 km/h (a traffic light, a rest) do not count, so a jam does not turn a car ride into "unknown" and a pause does not turn a run into a walk — to change: `MOVING_KMH`.
- **Limits are the maintainer's: 21 km/h or more = car ride, under 12 km/h = on foot, between = "unknown"**. Short city car rides can fall between; the user sets them by hand — to change: `DRIVE_KMH`, `FOOT_KMH`.
- **"On foot" covers walking and running**, one type — speed alone cannot split them reliably; the maintainer listed "walking/running" together — to change: add a type in `Ride.TYPES` (no migration needed for a new choice).
- **Car ride type = profile "drive role" (Conductor / Acompañante), applied when shown, not stored** — so changing the profile updates every car ride the user did not set by hand — to change: `Ride.ride_type()`.
- **Labels**: "Conductor" and "Acompañante" for the maintainer's "pilot" and "copilot"; "A pie", "Bicicleta", "Moto", "Otro", "Sin tipo" — to change: `Ride.TYPES` and `User.drive_role` choices.
- **Only an ended ride can get a type**, from the person who rode or the owner of the subject; a history share sees the type but cannot change it — to change: `ride_type` view.
- **Noise filter**: a ride must get 250 m from A and 300 m in total; a gap of 15 min without points ends a ride at its last point, and movement during the gap is not a ride — to change: `MIN_FAR_M`, `MIN_DISTANCE_M`, `GAP_S`.
- **Rides are found by the worker each 60 s, not in `/pub`** — the phone's request stays fast; an open ride shows "en curso" within 1 min. The worker rebuilds only from the end of the last ended ride, so a type set by hand never changes; the first tick reads the whole history (the backfill) — to change: `refresh()` in `tracker/rides.py`.
- **A ride stores no coordinates** — the history page draws A, B and the line from the points it already may show, so a ride cannot leak a hidden point or a point inside a privacy zone. Hidden and privacy-zone points are not part of a ride at all.
- **History page, not a new page**: the rides of the chosen days list under the map; a click draws the ride in orange with A and B — to change: a "Recorridos" page later if the list gets long.

## Move mode controls (2026-12-07)

- **The 1 point per second comes from the phone, not the server**: OwnTracks asks Android for a point each `moveModeLocatorInterval` s (default 10) but takes them up to 1 s apart unless `pegLocatorFastestIntervalToInterval` is on (default off in the code; its PREFERENCES.md says on — the code wins). Source: owntracks/android `BackgroundService.kt`, `DefaultsProvider.kt` at 4d33822b.
- **Per phone, on "Teléfonos", by the phone's owner** — the maintainer wants to turn it off from the app at once; the env switch `AUTO_MOVE_MODE` needs a redeploy. Staff cannot change another person's phone here — to change: `device_move_settings` view.
- **Default stays as today (about 1 s)**: the maintainer said 1 s "has been ok". Choosing 5/10/30/60 s sends both keys; choosing "1 s" again sends the peg off and the interval 10 back (the phone's defaults) — to change: `MOVE_INTERVALS`, `PHONE_DEFAULT_MOVE_S` in `tracker/modes.py`.
- **The peg also applies in significant mode**: with it on, the phone sends at most one point each `locatorInterval` (60 s by default) in significant mode too. Accepted: significant mode is meant to be sparse.
- **Switching off while the phone is in move mode sends significant mode with the next response**, so the battery drain stops within one point (about 1 s in move mode). Switching on sends nothing; the next fast point asks for move mode as before.
- **Unsent interval and mode requests are kept apart**: a new mode request replaces only an unsent mode request, never an unsent interval request.
- **"- Select an option -" → "- Elija una opción -"**: Django 6.1's new empty choice has no Spanish translation; set in `TrackerConfig.ready()`, as Django's notice says — to change: remove it when the `es` catalogue has it.

## History range and suggested places (2026-12-07)

- **"1 mes" = the last 30 days up to today** (31 calendar days, the most `HISTORY_MAX_DAYS` allows); "1 semana" = 7 days back, "1 día" = today. A button loads at once; "Personalizado" shows the date fields and loads when a date changes (the "Ver" button went away on 2026-12-15, LOC-03.9) — to change: `#range-presets` in `history.html`, the default in the `history` view.
- **A month of points can be large**: the page sends every shown point. In move mode at 1 point/s a month of driving could be several MB on a phone. Since 2026-12-15 a thinned summary loads first, see "History summary".
- **"Over 3 times" read as 3 or more** visits of 1 h or more in 30 days — to change: `MIN_VISITS` in `tracker/suggest.py`.
- **A visit = the time between two rides** (DRV-08), placed at the point where the ride before it ended (B). Tested on the pilot data first: a median of all stop points failed, because a still phone sends few points and some are several hundred meters off; B is confirmed by a later point within 100 m. Stops within 150 m are one place — to change: `_stops()`, `SAME_PLACE_M`.
- **Computed when the page opens, not stored**: no table, no worker job; one ride query plus one point query per long stop. Store them if the page gets slow.
- **Own data only**: suggestions come from the user's own subject, never from shared people, and are not written anywhere until the user saves a place — to change: `suggestions()` call in the `places` view.
- **"Usar" draws a circle** (radius = how far the visits spread + 50 m, between 75 and 200 m) and puts the cursor in the name field; nothing is saved without "Guardar lugar".
- **Fixed on the way**: `route.json` answered 500 for a range without visible points (a `zip(strict=True)` on an empty list). The page showed "No se pudo cargar la ruta." on empty days.

## History summary (2026-12-15)

- **The slow part was the download, not the query**: on a small home server, about 30,000 points took 0.55 s but were 4.2 MB, sent without compression. So the route response is now compressed (about 0.64 MB for the same points) — only this view, not the whole site, because map tiles use HTTP ranges — to change: `@gzip_page` on `route_json`.
- **The summary is computed on request, not stored**: SQLite picks the first point of each 10 s slot in under 0.1 s for those points. No table, no migration, no worker job, and nothing to rebuild when a point is hidden, a privacy zone changes or a phone sends old points late. Store it only if this query itself gets slow.
- **10 s, not the 60 s the maintainer suggested**: at 40 km/h, 60 s is 670 m, so the summary would cut across blocks; 10 s is 110 m. Cost on the same data: about 4,000 points instead of 850 — to change: `SUMMARY_SLOT_CHARS` in `tracker/views.py` (18 = 10 s, 16 = 1 min).
- **The summary is a subset of real points**, run through the same code as the full route, so shares, hidden points and privacy zones apply to it without a second rule. Each kept point takes the time up to the next one, so the heatmap adds up.
- **The summary counts as a read (CTL-05)**: one visit to the history now makes two requests. Reads of the same period within 10 min extend one row of "Quién consultó mi ubicación", as live reads already did, so "Veces" counts 2 per visit — to change: `log_read()` in `tracker/access.py`.
