# Contract: OsmAnd / Traccar Client receive (v2)

Covers: LOC-10.1, LOC-10.4, COM-03.3. Source facts: [research.md §4](../research.md). Traccar decoder: Apache-2.0, read only.

## Request

| Item | Value |
|---|---|
| Paths | `GET /osmand`, `POST /osmand` (form or JSON) |
| Identity | `id` / `deviceid` (query, form) or `device_id` (JSON) = `device.ident` |
| Auth | The protocol has none. `ident` must be 32+ random characters. Tailnet only |

## Field mapping

| Input | Point field | Conversion |
|---|---|---|
| `lat`, `lon`, `location` | `geom` | `location` = "lat,lon" |
| `timestamp` | `recorded_at` | Integer < 2^31 = seconds, else ms; ISO 8601; `yyyy-MM-dd HH:mm:ss` in `America/Costa_Rica`. Absent = reject (see below) |
| `speed` (query/form) | `speed_kmh` | knots × 1.852 |
| `coords.speed` (JSON) | `speed_kmh` | m/s × 3.6; negative = null |
| `bearing`, `heading`, `coords.heading` | `course_deg` | negative = null |
| `altitude`, `accuracy` | `alt_m`, `acc_m` | |
| `batt` / `battery.level` | `battery_pct` | JSON value × 100 |
| `charge` / `battery.is_charging` | `battery_state` | `true` = `charging` |
| `alarm` / `location.alarm` | `trigger` | `sos` = SOS rule (COM-03.3) |
| `is_moving`, `activity.type` | `moving`, `activity` | |
| anything else, `extras` | `extra` | Kept as JSON |

A point without a timestamp is rejected. "Server time" would make wrong history for queued points.

## Response

200 with an empty body on success. 404 for an unknown identity (Traccar behaviour). 503 when the database is not ready.
