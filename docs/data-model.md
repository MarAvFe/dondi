# Data model

Database: SQLite in WAL mode (ADR-005). The tables below were written for PostGIS; in SQLite each
`geography(Point)` column is two `float` columns (`lat`, `lon`), each polygon is a JSON list of `[lat, lon]`
pairs, `jsonb` is JSON text, and there are no partitions (ADR-009: no purge). Times are UTC (P-4).
v1 has no `group` table: all users on one server form one group.
Words: [glossary](glossary.md). Source fields: [research.md §3–4](research.md).

## 1. Overview

```
user ─┬─ membership ── group
      ├─ subject (kind=person) ── device ── point (partitioned by month)
      ├─ subject (kind=thing, owner=user) ── device
      ├─ share (owner → receiver, scopes, end time)
      ├─ place ── rule ── alert ── delivery
      ├─ api_token, webhook, channel
      └─ read_log
point ─→ stay ─→ visit (stay in a place)
stay → ride → ride (between stays)
daily_stat, place_daily, heat_cell   (aggregates, kept after purge)
```

## 2. People, groups and subjects

### `user` (Django auth user, extended)

| Field | Type | Note |
|---|---|---|
| `id` | bigint | |
| `username` | text, unique | Login name. Also the OwnTracks user (`X-Limit-U`) |
| `password` | text | Argon2 hash (ACC-01) |
| `display_name` | text | Card `name` |
| `phone_e164` | text, null | COM-01 links |
| `whatsapp_enabled`, `signal_enabled` | bool | COM-01 |
| `language` | text | Default `es-CR` |
| `is_admin` | bool | Manages users. No read right on locations (P-1) |
| `drive_role` | enum `driver`, `passenger` | The type of each car ride of this user (DRV-04.3). Default `driver` |

### `group` and `membership`

| Table | Field | Type | Note |
|---|---|---|---|
| group | `id`, `name` | | v1 has one group. The model permits more |
| membership | `group_id`, `user_id` | | Unique pair |
| membership | `role` | enum `member`, `guardian`, `child` | `guardian`/`child` used by CTL-07 only |

### `subject`

| Field | Type | Note |
|---|---|---|
| `id` | bigint | |
| `kind` | enum `person`, `thing` | LOC-10.3 |
| `user_id` | bigint, null | Set when `kind=person` |
| `owner_user_id` | bigint | The user who makes shares for this subject |
| `name` | text | Card `name` for things |
| `tid` | char(1–2), unique in the group | OwnTracks `tid` (F2, F3) |
| `face` | bytea, null | Card `face`, PNG or JPEG, max 192 × 192 |
| `home_place_id` | bigint, null | STA-01 |
| `retention_months` | smallint | Default 13 (ADR-009) |
| `speed_limit_kmh` | smallint | DRV-01.1, default 100 |
| `battery_limit_pct` | smallint | DEV-02.1, default 15 |

### `device`

| Field | Type | Source field | Note |
|---|---|---|---|
| `id` | bigint | | |
| `subject_id` | bigint | | |
| `protocol` | enum `owntracks`, `osmand`, `ha` | | |
| `ot_device` | text, null | `X-Limit-D`, `topic` part 3 | Unique per user |
| `ident` | text, null, unique | OsmAnd `id` / `device_id` | Random, 32 chars or more |
| `secret_hash` | text | Basic auth password | Argon2 (ACC-02) |
| `label` | text | | "Teléfono de Ana" |
| `last_point_at` | timestamptz | | Gap rule (DEV-03) |
| `status` | jsonb | `_type: status` → `android.{bo, ps, hib, loc, wifi, version}` | DEV-03.3 |
| `status_at` | timestamptz | | |
| `revoked_at` | timestamptz, null | | ACC-02.2 |

## 3. Points

### `point` (declarative partitions by month on `recorded_at`)

| Field | Type | OwnTracks | OsmAnd query / JSON | Note |
|---|---|---|---|---|
| `id` | bigint | | | |
| `subject_id` | bigint | | | Copy from device, for fast reads |
| `device_id` | bigint | | | |
| `recorded_at` | timestamptz | `tst` | `timestamp` / `location.timestamp` | Partition key |
| `created_at` | timestamptz, null | `created_at` | | |
| `received_at` | timestamptz | | | Server time. DAT-02 |
| `geom` | geography(Point) | `lat`, `lon` | `lat`,`lon` / `coords.latitude`,`.longitude` | |
| `acc_m` | int, null | `acc` | `accuracy` / `coords.accuracy` | Null when absent (0 is omitted by Android) |
| `alt_m` | int, null | `alt` | `altitude` / `coords.altitude` | |
| `vac_m` | int, null | `vac` | | |
| `speed_kmh` | real, null | `vel` | `speed` × 1.852 / `coords.speed` × 3.6 | Units differ by source (research §4) |
| `course_deg` | smallint, null | `cog` | `bearing`, `heading` / `coords.heading` | Negative JSON values = null |
| `battery_pct` | smallint, null | `batt` | `batt` / `battery.level` × 100 | |
| `battery_state` | enum `unknown`, `unplugged`, `charging`, `full`, null | `bs` (0–3) | `charge=true` → `charging` / `battery.is_charging` | |
| `conn` | char(1), null | `conn` | | `w`, `m`, `o` |
| `trigger` | text, null | `t` | `alarm=sos` → `sos` | `u` = manual (COM-02.1) |
| `monitoring` | smallint, null | `m` | | |
| `provider` | text, null | `source` | | |
| `in_regions` | text[], null | `inregions` | | Phone view. Server places are canonical |
| `moving` | bool, null | | `location.is_moving` | |
| `activity` | text, null | | `location.activity.type` | Hint for DRV-04.2 |
| `msg_id` | text, null | `_id` | | Debug only |
| `flags` | smallint bit set | | | `low_accuracy`, `implausible` (DAT-03), `late` (DAT-02), `imported` (LOC-11.4) |
| `extra` | jsonb, null | unknown fields, Queclink fields | custom attributes, `extras` | LOC-10.4 |

Not stored: `SSID`, `BSSID` (P-3), `topic` (derived), `tid` (on subject), `_type`.

Unique key: (`device_id`, `recorded_at`) → DAT-01.1. Indexes: (`subject_id`, `recorded_at` desc);
GiST on `geom` per partition.

### `latest_point` (one row per subject)

A copy of the newest accepted point. The map and the POST response read it. The receive transaction updates it.

### `ingest_reject`

| Field | Type | Note |
|---|---|---|
| `id`, `device_id`, `received_at` | | |
| `reason` | text | For example "missing lat" |
| `body` | bytea | Kept 30 days, then removed |

The server answers 2xx for these (F7: a bad message must not retry forever).

### `transition_event`

| Field | Type | OwnTracks | Note |
|---|---|---|---|
| `id`, `device_id`, `subject_id` | | | |
| `recorded_at` | timestamptz | `tst` | |
| `event` | enum `enter`, `leave` | `event` | |
| `place_id` | bigint, null | `wtst` → place `ot_tst` | Matched by the timestamp that the server pushed (LOC-05.4) |
| `desc` | text | `desc` | |
| `geom` | geography(Point), null | `lat`, `lon` | |
| `acc_m` | int, null | `acc` | |
| `trigger` | char(1) | `t` | `c` or `l` |

The server uses these as a hint. Server-side detection from points is the source of truth (LOC-05.1).

## 4. Places and alerts

### `place`

| Field | Type | Note |
|---|---|---|
| `id` | bigint | |
| `owner_user_id` | bigint | |
| `group_id` | bigint, null | Set = a group place (for example "Casa"). Visible to all members as an area. Not a share of locations |
| `name` | text | Waypoint `desc` |
| `kind` | enum `home`, `school`, `work`, `other`, `privacy` | `privacy` is a privacy zone: no point inside is stored, phones never get it, rules cannot use it (PRV-01) |
| `area` | geography(Polygon) | Circles are stored as polygons too, for one query path |
| `center` | geography(Point), null | Set for circles |
| `radius_m` | int, null | Set for circles. Waypoint `rad` |
| `ot_tst` | bigint, unique | The waypoint `tst` pushed to phones. Transitions return it as `wtst` |
| `push_to_phones` | bool | Polygons push their bounding circle (OwnTracks has circles only) |
| `source` | enum `dashboard`, `phone` | `phone` = imported from a `waypoint` message, waits for approval |

### `rule`

| Field | Type | Note |
|---|---|---|
| `id` | bigint | |
| `receiver_user_id` | bigint | Gets the alert. Needs an `alerts` share from the subject owner |
| `subject_id` | bigint | |
| `kind` | enum `arrive`, `leave`, `outside`, `not_arrived_by`, `near`, `battery_low`, `speed`, `gap`, `sos` | |
| `place_id` | bigint, null | |
| `other_subject_id` | bigint, null | `near` (LOC-08) |
| `params` | jsonb | Distance, latest time, days, active hours |
| `enabled` | bool | |

### `rule_state`

| Field | Type | Note |
|---|---|---|
| `rule_id`, `subject_id` | | Primary key |
| `state` | text | `inside`, `outside`, `near`, `far`, `low`, `ok`, ... |
| `candidate_count` | smallint | Hysteresis (LOC-05.2, LOC-07.2) |
| `changed_at` | timestamptz | |

### `alert` and `delivery`

| Table | Field | Note |
|---|---|---|
| alert | `id`, `rule_id`, `point_id`, `fired_at`, `text_es` | `text_es` holds a place name, never coordinates (ADR-007) |
| delivery | `alert_id`, `channel` (`ntfy`, `webhook`, `owntracks`), `status`, `tries`, `last_error` | |

## 5. Control, API and audit

### `share`

| Field | Type | Note |
|---|---|---|
| `id` | bigint | |
| `subject_id` | bigint | The owner of the subject makes the share |
| `receiver_user_id` | bigint, null | Null when `receiver_token_id` is set |
| `receiver_token_id` | bigint, null | A share to one API consumer |
| `scopes` | text[] | Subset of `live`, `history`, `statistics`, `alerts` |
| `precision` | enum `exact`, `approx` | CTL-06 |
| `starts_at` | timestamptz | |
| `ends_at` | timestamptz, null | CTL-02 |
| `revoked_at` | timestamptz, null | CTL-03 |

One SQL function `visible_subjects(reader, scope, at)` is the only read path (CTL-01.3).

### `api_token`

| Field | Note |
|---|---|
| `id`, `owner_user_id`, `name` | One token per consumer (API-01.1) |
| `prefix` | First 8 chars, shown in the dashboard |
| `hash` | SHA-256 of the token (API-01.3). Tokens are 32 random bytes, so a fast hash is enough |
| `scopes` | `read`, `ingest`, `events` |
| `last_used_at`, `revoked_at` | |

### `webhook`

`id`, `owner_user_id`, `url`, `secret` (HMAC key, stored in the encrypted volume), `events` text[], `enabled`.

### `channel`

`user_id`, `kind` (`ntfy`), `topic`, `enabled`, `quiet_from`, `quiet_to`.

### `read_log` (CTL-05)

`id`, `at`, `reader_user_id` or `reader_token_id`, `subject_id`, `scope`, `period_from`, `period_to`.
Write one row per request and subject, not per point. Kept 90 days.

### `pending_command`

`device_id`, `action` (`reportLocation`, `setWaypoints`, `status`), `payload` jsonb, `created_at`, `sent_at`.
The next POST response of that device carries it (F4).

## 6. Derived data (kept after purge)

| Table | Fields | Built by |
|---|---|---|
| `stay` | `subject_id`, `started_at`, `ended_at`, `center`, `radius_m`, `place_id` (null = no saved place), `point_count` | Worker, from points (M5) |
| `ride` | v1 (M4c): `subject_id`, `started_at`, `ended_at` (null while the ride goes on), `distance_m`, `avg_moving_kmh`, `auto_type` (`on_foot`, `drive`, `unknown`), `user_type` (empty until a user sets it). No coordinates: the history finds A and B among the points the reader may see. M5 adds `from_stay_id`, `to_stay_id`, `max_speed_kmh`, `max_speed_point`, `line` | Worker, from points (DRV-08) |
| `daily_stat` | `subject_id`, `local_date`, `distance_m`, `ride_count`, `ride_s`, `drive_distance_m`, `drive_s`, `max_speed_kmh`, `home_visits`, `home_arrival`, `home_departure`, `unknown_ride_count`, `point_count`, `gap_count` | Worker (M6) |
| `place_daily` | `subject_id`, `local_date`, `place_id` or `cluster_id`, `visits`, `seconds` | Worker (M6) |
| `heat_cell` | `subject_id`, `month`, `cell` (snap to ~150 m grid), `seconds` | Worker (M6) |
| `rollup_status` | `subject_id`, `month`, `complete`, `checked_at`, `point_count` | DAT-05.1 gate |

## 7. Import

`import_job`: `id`, `subject_id`, `kind` (`google_records`, `google_timeline`, `gpx`), `file_sha256` (unique per
subject → LOC-11.3), `status`, `points_added`, `created_at`. Imported points get the flag `imported`.
