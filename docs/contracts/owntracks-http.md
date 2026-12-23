# Contract: OwnTracks HTTP receive

Covers: LOC-01.4, LOC-05.4, COM-02, DEV-03.3, ACC-02, DAT-01–03, OPS-01.2. Source facts: [research.md §3](../research.md).

## Request

| Item | Value |
|---|---|
| Method, path | `POST /pub` (the OwnTracks Recorder path, so existing app setups work) |
| Auth | HTTP Basic. Username = `user.username`. Password = the device secret |
| Headers | `X-Limit-U` = username, `X-Limit-D` = `device.ot_device`. Both required. Both must match the credential |
| Content type | `application/json` |
| Body | One JSON object with `_type`, or empty |
| Max size | 64 KiB |

## Message handling

| `_type` | Action | Stored in |
|---|---|---|
| `location` | Validate `lat`, `lon`, `tst`. Store point. Run instant rules | `point`, `latest_point` |
| `transition` | Store. Use as hint for rules | `transition_event` |
| `waypoint`, `waypoints` | Store as places with `source=phone`. The owner approves them in the dashboard | `place` |
| `status` | Store on the device | `device.status` |
| `card` | Ignore. The dashboard owns cards | — |
| `lwt`, `steps`, `beacon`, `cmd`, `configuration`, `request` | Ignore | — |
| `encrypted` | Reject. Payload encryption is a later setup option (ADR-003) | `ingest_reject` |
| other | Reject | `ingest_reject` |

Validation: `lat` in [-90, 90], `lon` in [-180, 180], `tst` > 2009-01-01 and < now + 10 min.
Field mapping: [data-model.md §3](../data-model.md).

## Response

| Case | Status | Body |
|---|---|---|
| Accepted or duplicate | 200 | JSON array (architecture §4) |
| Empty body | 200 | `[]` |
| Malformed message, authenticated | 200 | The usual response array. The message goes to `ingest_reject` (F7) |
| Bad credential | 401 | none |
| Header mismatch, revoked device | 403 | none |
| Too large | 413 | none |
| Database not ready | 503 | none |

## Example (from a real Android app; to be captured at M1, task T1.02)

Request body shape, Android with `extendedData` on:
`{"_type":"location","_id":"…","acc":12,"alt":1150,"batt":81,"bs":1,"conn":"m","created_at":1764870000,"lat":9.955,"lon":-84.07,"m":1,"source":"fused","t":"p","tid":"AN","tst":1764869990,"vac":3,"vel":0,"topic":"owntracks/ana/phone"}`

This line is an illustration built from the source. Tests must use captured fixtures, not this line.
