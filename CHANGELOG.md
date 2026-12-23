# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow semver.

## [Unreleased]

### Removed
- History: the "Ver" button. A change of person or date loads at once, like the period buttons (LOC-03.9). Dates out
  of order or incomplete load nothing and say "Revise las fechas."

### Fixed
- Backups: old restic snapshots now expire (7 daily, 2 weekly). Before, every snapshot was kept, so a deleted history
  stayed in the backups (OPS-02.2, ACC-05).
- History: when a new period or person fails to load, the map is cleared. Before, the old route stayed as if it were
  the new one.

### Changed
- History (LOC-03.8): the route, heatmap and rides show first from a summary with one point per 10 s, then every point
  loads behind it. An open ride stays open when the detail arrives, and choosing another period stops the old load.
  The route response is compressed. Repeated history reads of one period within 10 min are one row in "Quién consultó
  mi ubicación".
- History route (LOC-03.7): two points more than 2 min and 250 m apart are no longer joined by a full line across the
  blocks; the gap shows as a thin, faint broken line. Route dots now appear from zoom 16, so a month of move mode no
  longer covers the streets.
- History: rides are grouped by day as rows a user can tap (DRV-08.6). A tap draws the ride and opens its duration,
  distance, average and top speed; the row says which number is the average. The ride type is an icon that opens the
  list of types. "Ruta / Mapa de calor" is one joined switch, apart from the period buttons, with labels over each.
- History route: the line in the person's color is what shows from far; the dots fade in from zoom 14, so their
  outlines no longer merge into a black line.
- "Reloj de 24 horas" on Perfil (ACC-07.3): all times show as 14:05 instead of 2:05 p. m., kept per browser like the
  dark look.
- Phones: revoked phones sit in a closed "Teléfonos revocados" group. A revoked phone with no points and no
  transitions can be deleted (DEV-05); one with points stays, and the page says why.
- Dark look (ACC-07): "Tema oscuro" on Perfil turns every page carbon, with the dark base map. The browser keeps
  the choice in a cookie, so each phone or computer has its own; the account stores nothing. `THEME=dark` makes
  `tools/screenshot.mjs` shoot the dark look.
- New look for the whole dashboard (docs/ui-style.md): cream paper, ink outlines and hard shadows on buttons and
  cards, a calm cream base map. On phones the map fills the screen, the panel sits at the bottom (its handle makes it
  small) and a tab bar replaces the row of links: Mapa, Historial, Lugares, Alertas and "Más" for the rest. On wide
  screens the tabs go to the top and the panel floats on the left.
- Each person has one color, from the subject ID, on the map marker, the card and the history route. People on the
  live map are round markers with the `tid` and the name; a point older than 1 h is gray. A card says "En <lugar>"
  when the person is in one of the viewer's places, shows the battery with an icon, and opens its actions (Centrar,
  Llamar, WhatsApp, Pedir ubicación) on a tap. Fitting and centering leave room for the panel.
- The privacy zone help on Lugares opens from "¿Qué es una zona privada?".
- `tools/screenshot.mjs` shoots every page at phone and wide sizes and fails on a console error, a failed request or
  a request that leaves the server.

### Added
- Places too small to see on the map (under 12 px from center to border) show as a pin of fixed size, green for a
  place and purple for a privacy zone, so they stay visible when zoomed out (LOC-07.4).
- The places form keeps a privacy zone inside the size limit: it lowers the radius to the limit and refuses a polygon
  corner that makes the zone too large, with a message, instead of an error after saving (PRV-01.11).
- On the phone setup page, the QR code is also a link: on the phone that will run OwnTracks, a tap opens the app
  with the configuration (ACC-03.3).
- History opens on the user's own person (LOC-03.6).
- History opens on the last month, with buttons for 1 month, 1 week, 1 day and a custom range (LOC-03.5).
- "Lugares sugeridos" on Lugares (LOC-12): places where the user stopped 1 h or more, 3 times or more in the last
  30 days, that no saved place covers. "Usar" draws the circle; the user names it and saves. Own data only.
- Rename a phone on "Teléfonos" (DEV-04). The phone keeps working: its OwnTracks device ID does not change.
- "Teléfonos" has move mode controls per phone (DRV-07.5, DRV-07.6): a switch that also sends a phone in move
  mode back to normal mode with its next post, and the time between points in move mode (5, 10, 30 or 60 s;
  by default the phone keeps its own, about 1 s). Adds two columns to `device` (migration 0004).
- Rides that start and end by themselves (DRV-08): a ride starts when a person leaves a 100 m circle and ends after
  5 min within 100 m. The history page lists each ride with its times, distance and average moving speed; a click
  draws it with A and B. The type comes from the speed: 21 km/h or more is a car ride (driver or passenger, from a
  new profile setting), under 12 km/h is on foot, between has no type. The person who rode can change the type
  after the ride. Adds the table `ride` and the column `user.drive_role` (migration 0003); the first worker run
  finds the rides in the whole history.
- Privacy zones (PRV-01..03): a place of kind "Zona privada", at most 400 m from its center to its farthest point.
  The server stores no new point inside it; entering and leaving each store one point on the border, chosen from points
  outside only. Points already stored inside are hidden from other users, never deleted, and come back when the zone
  is deleted. Other users see the zone only as one even heat area in the heatmap, sized by the time spent inside.
  Phones do not receive the zone, rules cannot use it, and phone transitions inside lose their coordinates.
  Adds the column `device.in_privacy_zone` (migration 0002).
- Nightly backups to two restic repositories (host folder and off site), 7 daily + 2 weekly retention, a Sunday check
  of 10% of the data, an optional dead-man's-switch ping, and a restore test that restores through restic.

### Changed
- Rename the project from tracklytics to dondi: app name, image, database file `dondi.sqlite3`, backup file prefix
  `dondi-` and metric prefix `dondi_`. Existing installs must rename the database and the metric before upgrading
  (see docs/deployment.md).

### Added
- Receive OwnTracks HTTP posts at `/pub`: per-phone secrets, header checks, one stored point per phone and time,
  late, low-accuracy and implausible flags, SSID/BSSID dropped, 401/403/413/503 answers the phone app retries on.
- Answer each post with the shared people (cards and latest points), places as phone regions, in-app alert
  transitions, "send location now" and a daily status request.
- Dashboard in Spanish: live map refreshed every 10 s, route history, places (circle or polygon), alerts with
  rules (arrive, leave, safe zone with hours, low battery), shares with time limits, "who looked at my location",
  phones with a one-time QR setup code, profile, API tokens.
- Push alerts through the operator's own ntfy, gap detection and battery-saver reminders in a worker.
- Local base map (MapLibre + PMTiles, fonts and sprites served from the app); a plain background when no map file.
- API v1 (`/api/v1/subjects`, `/latest`) and `/metrics` for Grafana, both behind tokens.
- Docker image and compose file (127.0.0.1 only, read-only, no capabilities), backup and restore-test scripts,
  `seed_demo`, replay, screenshot and map download tools.
- Checks: denial matrix over every route, egress and fixture checks, secret scan, all in `./selftest.sh`.
- Specification: Phase 0 discovery record, requirements with acceptance criteria, glossary, ADRs for D1–D7 plus
  map tiles and retention, architecture, data model, receive and API contracts, plan with milestones and an
  assumptions register, open questions.
- `CONSTRAINTS.md`, agents (orchestrator, thinker, coder, reviewer), skills (`ste-docs`, `privacy-guard`).
- "Personas" page for the admin: add people with a one-time password, set up a phone for someone else, and move a
  phone registered to the wrong person, with its points.
- Heatmap of time spent on the history page.
- The map's person button is now called "Centrar".
- Automatic move mode: phones report each 10 s during a ride and go back to normal after 5 min still
  (needs "Remote configuration" on in OwnTracks; new QR codes turn it on; `AUTO_MOVE_MODE=0` turns it off).
- Admin password reset on "Personas" (the person sees it in their read log) and "Cambiar mi contraseña" under Perfil.
- Hide a wrong point from a route (and show it again); nothing is deleted.
- `./selftest.sh` with a docs checker for controlled words, requirement IDs, ADR fields and sentence length.

### Fixed
- The history answered with an error for a range without points ("No se pudo cargar la ruta.").
- A selected ride stays on the map in the heatmap view, drawn above the heat.
- Profile hints and the empty choice in selects were in English; they are in Spanish now.
- The server log shows each request again (Django had silenced gunicorn's access log), and each refused phone
  request now logs one line with the reason, user name and phone name, never the secret or the location.
- A new account's password now shows on its own page; it was easy to miss at the top of "Personas".
- Battery-saver reminders now name the real cause when OwnTracks has location only while open: Android reports
  `loc` as 0 to -4, not 0/1.
