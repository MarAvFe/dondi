# Architecture

Status: accepted for v1. It follows the decisions in [decisions/](decisions/README.md). A host-specific setup is in
[deployment.md](deployment.md).

## 1. Components

```mermaid
flowchart LR
    subgraph phones["Phones (tailnet)"]
        OT["OwnTracks app<br/>HTTP mode"]
        NT["ntfy app<br/>(optional)"]
    end
    BR["Browser<br/>(dashboard)"]
    HA["Home Assistant<br/>(v2)"]

    subgraph host["Host"]
        TS["tailscale serve<br/>HTTPS :443"]
        subgraph app_c["Container: app"]
            APP["Django app<br/>receive · dashboard · API"]
        end
        subgraph worker_c["Container: worker"]
            WK["Worker loop<br/>gaps · reminders · delivery"]
        end
        DB[("SQLite file<br/>DATA_DIR")]
        TILES[("PMTiles map file<br/>DATA_DIR")]
        NTFY["ntfy server<br/>(self-hosted, optional)"]
    end

    OT -- "POST /pub" --> TS
    BR --> TS
    HA -. "Bearer token" .-> TS
    TS --> APP
    APP --> DB
    APP --> TILES
    WK --> DB
    WK -- "push" --> NTFY
    NTFY --> NT
    APP -- "POST response:<br/>users, places, commands,<br/>in-app alerts" --> OT
```

| Component | Container | Job |
|---|---|---|
| app | `app` | Receives points. Serves the dashboard, the map, the API. Runs instant rules |
| worker | `worker` | Each 60 s: gaps, reminders, alert delivery to ntfy. Same image as `app` |
| database | none | One SQLite file in `DATA_DIR` (WAL mode). The only state |
| ntfy | outside this project | Optional push channel. The host runs it as a separate service |

## 2. Code layout

| Path | Holds | Rule |
|---|---|---|
| `tracker/domain.py` | Pure Python: distance, point in area, hysteresis, unit conversion | No Django import |
| `tracker/owntracks.py` | OwnTracks message parsing and the POST response | No rule logic |
| `tracker/access.py` | `visible_subjects()` and the read log | The only read path (CTL-01.3) |
| `tracker/rules.py` | Rule evaluation and alert creation | Uses domain code |
| `tracker/delivery.py` | ntfy delivery | The only module that makes outbound HTTP |
| `tracker/views.py`, `templates/`, `static/` | Dashboard, map, API | Static files are local. No CDN |
| `tests/fixtures/` | OwnTracks payloads | Synthetic until real captures replace them (C-6) |

## 3. Receive flow

```mermaid
sequenceDiagram
    participant P as Phone (OwnTracks)
    participant A as app /pub
    participant D as SQLite
    P->>A: POST JSON + Basic auth + X-Limit-U/D
    A->>A: check credential and headers (401 / 403)
    alt empty body
        A-->>P: 200 []
    else bad message
        A->>D: store in ingest_reject
        A-->>P: 200 [] (F7: no retry storm)
    else location
        A->>D: insert point (skip duplicate), flags, latest point
        A->>A: instant rules → alerts
        A->>D: read visible users, places, commands, in-app alerts
        A-->>P: 200 [cards, locations, transitions, cmds]
    end
```

Database error: the app returns 503. The phone keeps the point and tries again (F7).

## 4. POST response

| Item | When | Requirement |
|---|---|---|
| `card` per visible subject | When the visible set or a name changed, or after 24 h | LOC-01.4 |
| `location` per visible subject | Each response; latest point only; `tid` of that subject | LOC-01.4 |
| `transition` | New in-app alerts (arrive, leave, outside) for this user | ADR-007 |
| `cmd clearWaypoints` + `cmd setWaypoints` | When the places for this user changed | LOC-05.4 |
| `cmd reportLocation` | When a user asked for this phone's location | COM-02.2 |
| `cmd status` | Once each 24 h | DEV-03.3 |

## 5. Rules

```mermaid
stateDiagram-v2
    [*] --> unknown
    unknown --> inside: point inside (no alert)
    unknown --> outside: point outside (no alert)
    outside --> inside: 2 points inside, or 1 point inside with acc ≤ 50 m → arrive
    inside --> outside: 2 points outside the area + max(30 m, acc) → leave / outside
```

| Rule kind | Runs | Logic |
|---|---|---|
| `arrive`, `leave` | instant | State machine above, per rule |
| `outside` (safe zone) | instant | As `leave`, only inside the active hours |
| `battery_low` | instant | Below the limit; re-arm when charging, full, or 5 % above the limit |
| `gap` reminder | worker | 3 gaps of 45 min in 7 days → reminder to the phone owner, with the cause from `status` |

All rules:
- The receiver must have an `alerts` share at fire time. Else the rule fires nothing.
- A late point (more than 10 min old at receipt) updates state but fires nothing (DAT-02).
- An `implausible` point changes nothing (DAT-03.2).
- A point older than the last point that the rule saw changes nothing.

## 6. Access model (default deny)

```mermaid
flowchart TD
    R["Any read: map, history, API,<br/>POST response, rules, alerts"] --> V{"visible_subjects(reader, scope, now)"}
    V -->|own subject| OK["data"]
    V -->|active share with scope| OK
    V -->|else| NO["nothing (404)"]
    OK --> L["read log (CTL-05)<br/>for other users' subjects"]
```

- The admin role manages accounts. It has no bypass. The Django admin site does not register location models.
- The denial matrix test calls every URL route as a user with no shares (C-1).
- Honest limit: the operator of the host can read the database file directly.

## 7. Outbound calls

| Destination | Why | Control |
|---|---|---|
| ntfy on the tailnet | Push alerts | `NTFY_URL` setting; only `tracker/delivery.py` sends |

The dashboard sends `Content-Security-Policy: default-src 'self'`. `tools/check_egress.py` fails on outside URLs in
templates and static files, and on HTTP client imports outside `tracker/delivery.py`.
No third-party telemetry. Self-hosted telemetry may come later, off by default.

## 8. Security

| Threat | Control |
|---|---|
| A stolen device credential | Per-device secret; revoke one device; `X-Limit-U/D` must match |
| A compromised server rewrites phone settings | The server never sends `setConfiguration` |
| A token leak | Token per consumer; SHA-256 at rest; revoke; scope limited to the owner's view |
| Brute-force login | Argon2 passwords; login rate limit |
| Web attacks | Django CSRF, secure cookies behind HTTPS, CSP, no inline scripts |
| Data to third parties | Section 7; local map tiles (ADR-008) |
| Disk theft | Setup option: put `DATA_DIR` on an encrypted volume (ADR-003) |
| Container escape | Non-root user, `read_only`, `cap_drop: ALL`, `no-new-privileges` |

## 9. Deployment shape

- One compose file, two services from one image: `app` (gunicorn) and `worker`. Both mount `DATA_DIR`.
- `app` binds `127.0.0.1:8470`. `tailscale serve` gives HTTPS on the tailnet. No LAN port.
- Health: `/healthz` returns `ok` and no data.
