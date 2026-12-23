# Contract: read API, events, webhooks

Covers: API-01–05, CTL-01.3, CTL-05. Version prefix: `/api/v1`. Tailnet only (OPS-05).

## Auth

`Authorization: Bearer <token>`. The token acts as its owner user. It sees only
`visible_subjects(owner, scope, now)`, narrowed by shares to the token if any (data-model §5).
Each call writes `read_log`.

## Endpoints

| Method, path | Scope | Release | Returns |
|---|---|---|---|
| `GET /subjects` | `read` | v1 | Visible subjects: id, name, tid, kind |
| `GET /subjects/{id}/latest` | `read` + share `live` | v1 | Latest point, battery, current place, age |
| `GET /subjects/{id}/points?from&to` | `read` + share `history` | v2 | GeoJSON FeatureCollection. Max 31 days per call |
| `GET /subjects/{id}/rides?from&to` | `read` + share `history` | v2 | Rides with lines |
| `GET /subjects/{id}/statistics?period=day\|week\|month&date` | `read` + share `statistics` | v2 | STA values and change against the previous period |
| `GET /events?after=<cursor>` | `events` | v2 | Arrivals, departures, alerts. Cursor = event ID |
| `POST /ingest` | `ingest` | v2 | One point from Home Assistant (API-04). Body: `subject_id`, `lat`, `lon`, `recorded_at`, optional fields as in data-model §3 |

Errors: 401 bad token, 403 no share (same body as 404, so a caller cannot probe subject IDs), 404, 429.

## Webhooks (v2)

| Header | Value |
|---|---|
| `X-Tracker-Event` | `arrive`, `leave`, `alert`, `sos`, `battery_low` |
| `X-Tracker-Delivery` | UUID, the same on each try |
| `X-Tracker-Signature` | `sha256=` + HMAC-SHA256(secret, body) |

Body: event ID, time, subject (id, name), place name, rule kind. No coordinates unless the webhook owner
has a `live` share and the webhook has `include_location` on. Tries: 1 min, 5 min, 30 min, then each 2 h for 24 h.

## Home Assistant (v2, API-05)

Option chosen at M7, after a test:
1. Forward OwnTracks-format messages to HA's built-in OwnTracks integration webhook (least new code).
2. A small HA custom integration that polls `/subjects/{id}/latest`.
