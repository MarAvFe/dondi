# dondi

*Dondi* is how Costa Ricans say "¿dónde andan?" ("where are they?"), which is the question this app answers.

**Your family's locations on your own server: live map, history, places and alerts, with the OwnTracks phone app.**

![Live map with two demo people and their places, with the people panel on the left](docs/img/map.png)

<img src="docs/img/map-phone.png" alt="The same page on a phone: map on top, people panel and tab bar below" width="260">

## What it does

- Shows where each person is, only if that person shares it with you. Nobody sees anything by default.
- Keeps the history and draws the route for a day or a date range.
- Places as circles or polygons. Alerts when someone arrives, leaves, or leaves a safe zone in set hours, and on
  low battery. Alerts show in the dashboard, in the OwnTracks app, and as push through your own ntfy if you have one.
- Each person sees who looked at their location, and can stop a share at any time.
- Runs on a home server, reachable only through Tailscale. No analytics, no map provider watching.

## How a person joins

1. Install Tailscale (with "Always-on VPN") and OwnTracks on the Android phone.
2. Log in to the dashboard, open **Teléfonos**, and scan the QR code with the phone camera.
3. Open **Compartir** and choose who can see you, what, and for how long.

## Run it

See [docs/deployment.md](docs/deployment.md). In short: copy `.env.example` to `.env`, fill it in,
`docker compose up -d --build`, `tailscale serve` port 8470, and optionally run `tools/get_map.sh` once for the
base map.

To try it on your machine with demo data, see [DEVELOPING.md](DEVELOPING.md).

Licence: MIT. Map data © OpenStreetMap contributors; map style and fonts: see `tracker/static/tracker/vendor/licenses/`.
