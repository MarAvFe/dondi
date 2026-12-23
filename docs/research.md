# Phase 0: discovery record

Date: 2026-12-04. Author: Claude (Opus 5.5), lead engineer session.
This file records what Phase 0 found. Other documents refer to it by section number.

## 1. Earlier projects

Phase 0 read the maintainer's other projects for reusable practices. That inventory is private and is not in this
repository. Section 2 keeps the practices and the reasons.

## 2. Practices found

### 2.1 Practice table

| Practice | Verdict | Why |
|---|---|---|
| Spec before code, with an assumptions register and a cheap test per assumption | Reuse as is | Location protocols are outside behaviour. Section 3 of this file already caught 9 booklet errors. |
| `docs/DECISIONS.md`: reading taken — reason — how to change | Reuse as is | Small choices. Large choices go to ADRs in `docs/decisions/`, as the brief asks. |
| One self-test command that prints `SELFTEST PASS` | Adapt | Add Django checks, the share-denial matrix and the docs checker. |
| uv + ruff (format before check) + pytest | Reuse as is | The maintainer's usual tools. |
| ruff rule set with `S` (bandit) | Adapt | Security lint suits a server with sensitive data. |
| mypy | Adapt | Use it on the domain code. Django typing stubs add cost. |
| Hosted error reporting | Skip | Third-party telemetry. Forbidden by the guardrails. |
| `CONSTRAINTS.md`: each rule with the command that checks it, plus a guard skill | Adapt | Privacy rules need the same ratchet. Adapted as `privacy-guard`. |
| Mechanical content gates | Adapt | Here: `tools/check_docs.py` for STE words and requirement IDs. |
| Hardened container: `read_only`, `cap_drop: ALL`, `no-new-privileges`, healthcheck | Reuse as is | It costs nothing and limits an escape. |
| Ports bound to specific interfaces, never all | Adapt | Bind to `127.0.0.1`. Tailscale `serve` gives tailnet HTTPS (ADR-002). |
| Family data needs a dated restore test and failure alerts | Reuse as is | This service holds family data from its first user. |
| Manual monthly container updates, previous image kept one cycle | Reuse as is | A bad update is easy to undo. |
| Secret-pattern scan in self-test | Adapt | Add OwnTracks device secrets and API token patterns. |
| ntfy for alerts | Adapt | Location content must not go to the public `ntfy.sh` (ADR-007). |
| README for users, `DEVELOPING.md` for builders, `PROMPT.md` for provenance, `CHANGELOG.md` `[Unreleased]` | Reuse as is | The maintainer's standing rules. |
| Family-facing text in Costa Rican Spanish, internal text in English | Reuse as is | The dashboard is family-facing. |

### 2.2 Skills and agents

| Name | Kind | Use in this project |
|---|---|---|
| `doubt`, `interview-me`, `release` | global skills | The maintainer's own setup. Not in this repository. |
| `constraint-driven-development` | skill (MIT) | Copied and adapted as project skill `privacy-guard`. |
| ponytail | plugin (MIT) | Rule text vendored into the `coder` agent. See 2.3. |
| `orchestrator`, `thinker`, `coder`, `reviewer` | agents | Created in `.claude/agents/`. The flow from the brief. |
| `ste-docs` | skill | Created. It keeps STE rules and the word list in one place for all agents. |

### 2.3 Ponytail (DietrichGebert/ponytail, commit `ebd8654`, v5.3.3, MIT)

- What it is: a rule set ("the best code is the code never written") injected by `SessionStart`,
  `UserPromptSubmit` and `SubagentStart` hooks, plus skills `ponytail-review`, `ponytail-audit`,
  `ponytail-debt`, `ponytail-gain`.
- Network: by default it sends nothing. An optional `webhookUrl` posts a per-turn usage row. The
  default "ledger" writes a CSV in `~/.config/ponytail/band/`.
- Fit here: high for the `coder` agent. The rules match the brief: "keep the system small", "never
  cut validation at trust boundaries, security, error handling that prevents data loss".
- Proposal: copy the ~25 lines of `AGENTS.md` into `.claude/agents/coder.md` with the MIT notice.
  A vendored copy is pinned and reviewable. Hooks run on every prompt in every project, and its own
  version can change under us.

## 3. OwnTracks JSON protocol

Sources: the booklet pages `tech/json`, `tech/http`, `features/friends`, `features/card`,
`features/remoteconfig` (read 2026-12-04), and the Android source
[owntracks/android](https://github.com/owntracks/android) at commit `4e99d4c` (2026-12-02), licence
**EPL-1.0**. The source was read only. No code is copied.

Rule: where the booklet and the Android source disagree, the source wins for "Android". The column
"Booklet" shows the booklet marker. "Final" is the value the design uses. iOS marks come from the
booklet only. They are not tested.

### 3.1 `_type: location`

| Field | Type, unit | Booklet | Android source | Final | Note |
|---|---|---|---|---|---|
| `lat` | float, degrees | iOS, Android | always sent | Both | Required |
| `lon` | float, degrees | iOS, Android | always sent | Both | Required |
| `tst` | int, epoch s | iOS, Android | sent | Both | Required. Time of the GPS fix |
| `acc` | int, m | iOS, Android | sent, omitted when 0 | Both | |
| `alt` | int, m | iOS, Android | sent, omitted when 0 | Both | Some phones always send 0 |
| `vac` | int, m | iOS | sent (Android 8+), omitted when 0 | Both | Booklet out of date |
| `vel` | int, km/h | iOS, Android | sent, omitted when 0 | Both | Android: `speed × 3.6`, truncated |
| `cog` | int, degrees | iOS | sent (`bearing`), omitted when 0 | Both | Booklet out of date |
| `batt` | int, % | iOS, Android | sent if `extendedData` | Both | |
| `bs` | int enum | iOS, Android | sent if `extendedData` | Both | 0 unknown, 1 unplugged, 2 charging, 3 full |
| `conn` | string enum | iOS, Android | sent if `extendedData` | Both | `w` Wi-Fi, `m` mobile, `o` offline |
| `t` | string enum | iOS, Android | sent | Both | See 3.2 |
| `tid` | string | iOS, Android | sent | Both | Required for HTTP. Android: max 2 letters or digits |
| `inregions` | string list | iOS, Android | sent | Both | Names of phone regions that hold the point |
| `inrids` | string list | iOS, Android | not in source | iOS | Booklet out of date for Android |
| `created_at` | int, epoch s | iOS, Android | always sent | Both | Time the message was made |
| `m` | int enum | iOS | sent if `extendedData` | Both | -1 quiet, 0 manual, 1 significant, 2 move |
| `topic` | string | iOS, Android ≥ 2.4 | sent in HTTP mode only | Both | `owntracks/<user>/<device>` |
| `_id` | string | Android | always sent | Android | Random message ID |
| `source` | string | not listed | sent if `extendedData` | Android | Location provider, for example `fused` |
| `SSID` | string | iOS | sent if `extendedData` (Wi-Fi only) | Both | The design drops it (data minimization) |
| `BSSID` | string | iOS | sent if `extendedData` (Wi-Fi only) | Both | The design drops it |
| `rad` | int, m | iOS | not in source | iOS | |
| `p` | float, kPa | iOS | not in source | iOS | |
| `poi`, `image`, `imagename`, `tag` | string | iOS | not in source | iOS | |
| `motionactivities` | string list | iOS | not in source | iOS | |
| Queclink fields (`odometer`, `ign`, `vin`, ...) | various | no marker | not in source | Neither | Vehicle tracker firmware. Kept in `extra` (LOC-10) |

### 3.2 Values of `t` in a location

| Value | Meaning | Booklet | Android source |
|---|---|---|---|
| (absent) | automatic update | Both | Both |
| `p` | ping (periodic, default every 15 min on Android) | Both | Both |
| `c` | region enter or leave | Both | Both |
| `u` | manual send by the user | Both | Both |
| `r` | reply to `reportLocation` | Both | Both |
| `m` | significant motion sensor | not listed | Android |
| `t` | timer in move mode | iOS | iOS (declared, not made) |
| `b`, `C`, `v` | beacon, follow region, frequent locations | iOS | iOS |

### 3.3 `_type: transition`

| Field | Type | Booklet | Android source | Final |
|---|---|---|---|---|
| `tst` | int, epoch s | Both | sent | Both |
| `wtst` | int, epoch s | Both | sent | Both. Links the event to the waypoint `tst` |
| `lat`, `lon` | float | Both | sent | Both |
| `acc` | int, m | Both | sent | Both |
| `event` | `enter` / `leave` | Both (values marked iOS) | sent | Both |
| `desc` | string | Both | sent | Both |
| `t` | `c` circle, `l` location, `b` beacon | Both | sent (`c`, `l`) | Both (`b` iOS) |
| `tid` | string | iOS | sent | Both |
| `rid` | string | Both (Android after 2021-01) | not in source | iOS |

### 3.4 `_type: waypoint`

| Field | Type | Booklet | Android source | Final |
|---|---|---|---|---|
| `desc` | string | Both | sent | Both |
| `lat`, `lon` | float | Both | always sent | Both |
| `rad` | int, m | Both | sent | Both |
| `tst` | int, epoch s | Both | always sent | Both. Android: unique per region |
| `uuid`, `major`, `minor` | beacon fields | iOS | not in source | iOS |
| `rid` | string | iOS | not in source | iOS |

### 3.5 `_type: lwt` and `_type: card`

| Type | Field | Booklet | Android source | Final | Note |
|---|---|---|---|---|---|
| lwt | `tst` | Both | sent | Both | MQTT only. The broker publishes it when a client drops. Not used over HTTP |
| card | `tid` | Both (required) | sent | Both | The key that links a card to locations |
| card | `name` | Both | sent | Both | |
| card | `face` | Both | sent | Both | Base64 image, 192 × 192 recommended |

### 3.6 Other types that matter to the design

| Type | Android | Use |
|---|---|---|
| `status` | sends `android: {wifi, ps, bo, hib, loc, version, flavour}` | `bo` = battery optimization, `ps` = power save, `hib` = app hibernation: 0 = pass, 1 = fail. `loc`: 0 = background + fine, -1 = background + coarse, -2 = foreground + fine, -3 = foreground + coarse, -4 = disabled (-2 was seen on a real phone). DEV-03 uses them |
| `cmd` | receives `reportLocation`, `setWaypoints`, `waypoints`, `status`, `clearWaypoints`; `setConfiguration` only if `remoteConfiguration` is on | Server pushes places as phone regions |
| `waypoints` | sends on request | Server imports regions that a user made on the phone |
| `encrypted` | sends and receives | Needed only if a relay sees the traffic (ADR-002) |
| `steps`, `beacon`, `request` | not supported | Not used |

### 3.7 Android behaviour that the server design depends on (source `4e99d4c`)

| ID | Finding | Where | Effect on design |
|---|---|---|---|
| F1 | HTTP mode parses the response body as an array of messages and processes each | `HttpMessageProcessorEndpoint.kt` | Friends' locations, cards and commands ride on the POST response |
| F2 | Locations and cards from the response get the topic `owntracks/http/<tid>` | same file, `onFinalizeMessage` | Each `tid` must be unique in the group |
| F3 | `tid` keeps max 2 letters or digits | `StringMaxTwoAlphaNumericChars.kt` | Max ~1,300 subjects per group. Enough |
| F4 | Commands over HTTP are accepted if `cmd` is on. Topic is not checked in HTTP mode | `MessageProcessor.kt` | Server can push `setWaypoints`, `reportLocation`, `status` |
| F5 | Defaults: `cmd` on, `remoteConfiguration` off, `extendedData` on, monitoring significant, displacement 500 m, interval 60 s, ping 15 min, move-mode interval 10 s | `DefaultsProvider.kt` | No phone setup needed for F4. Server cannot change phone settings. Gap rule: 3 missed pings = 45 min |
| F6 | An encrypted response must be one `encrypted` message. The decrypted text can be an array | `Parser.kt` | Relay option keeps working with friends |
| F7 | Location messages retry up to 100,000 times | `MessageLocation.kt` | Server down = data late, not lost. Bad messages must get a 2xx or they retry forever |
| F8 | Exported broadcast intents `SEND_LOCATION_USER` and `CHANGE_MONITORING` | `AndroidManifest.xml` | Automation apps can force move mode in the car (DRV accuracy) |
| F9 | HTTP headers: `X-Limit-U` (username), `X-Limit-D` (device ID), Basic auth if a username is set | `HttpMessageProcessorEndpoint.kt` | Server checks headers against the credential |

Booklet errors noted: `subQos` typed boolean; transition `tid` marked iOS only; `cog`, `vac`, `m`,
`SSID`, `BSSID` marked iOS only; `inrids` and `rid` marked Android. The remoteconfig page and the
JSON page disagree on the waypoint key (`tst` against `desc`).

## 4. Traccar Client / OsmAnd protocol

Sources: `traccar.org/osmand`, `traccar.org/client`, `traccar.org/client-configuration` and
`OsmAndProtocolDecoder.java` (Traccar server, **Apache-2.0**), read 2026-12-04; Traccar Client source
`traccar/traccar-client` commit `94dd73f` (**Apache-2.0**, Flutter). Read only.

### 4.1 Query or form format (GET, or POST `application/x-www-form-urlencoded`)

| Parameter | Aliases | Type, unit | Meaning |
|---|---|---|---|
| `id` | `deviceid` | string | Device identifier. Unknown = HTTP 400 |
| `timestamp` | | epoch s or ms, ISO 8601, or `yyyy-MM-dd HH:mm:ss` | Below 2^31 = seconds. Absent = server time |
| `lat`, `lon` | `location=lat,lon` | float, degrees | Absent = last known position |
| `speed` | | float, **knots** | |
| `bearing` | `heading` | float, degrees | |
| `altitude` | | float, m | |
| `accuracy` | | float, m | |
| `hdop` | | float | |
| `batt` | | float, % | |
| `charge` | | `true`/`false` | Only `true` means charging |
| `valid` | | `true`/`1`/`false`/`0` | GPS validity |
| `driverUniqueId` | | string | |
| `cell` | | `mcc,mnc,lac,cid[,rssi]` | Repeatable |
| `wifi` | | `mac,rssi` | Repeatable |
| `notificationToken` | | string | Push token. Ignore here |
| `alarm` | | string | Stored as a plain attribute. `sos` from the SOS button |
| any other | | number, boolean or string | Stored as a custom attribute |

### 4.2 JSON format (POST `application/json`, current Traccar Client)

| Path | Type, unit | Meaning |
|---|---|---|
| `device_id` | string | Device identifier. Unknown = HTTP 404 |
| `location.timestamp` | ISO 8601 string | Required |
| `location.coords.latitude`, `.longitude` | float | |
| `location.coords.speed` | float, **m/s** | Negative = unknown |
| `location.coords.heading` | float, degrees | Negative = unknown |
| `location.coords.accuracy` | float, m | |
| `location.coords.altitude` | float, m | |
| `location.is_moving` | bool | Motion state |
| `location.odometer` | int, m | |
| `location.event` | string | Plugin event name |
| `location.mock` | bool | Mock location |
| `location.activity.type` | string | still, on_foot, in_vehicle, ... |
| `location.battery.level` | float, 0–1 | |
| `location.battery.is_charging` | bool | |
| `location.alarm` | string | `sos` from the SOS button |
| `location.extras` | object | Copied as custom attributes |

Response: HTTP 200 with an empty body on success.

### 4.3 Traccar Client findings

- It has a "Send SOS" button and a home-screen shortcut. Both send `alarm: 'sos'`
  (`lib/main_screen.dart`, `lib/quick_actions.dart`).
- It depends on `firebase_analytics`, `firebase_crashlytics` and `firebase_messaging` (`pubspec.yaml`).
  **That is third-party telemetry on the phone.** COM-03 cannot use the store build as is.
- Its default server URL is `demo.traccar.org`. Onboarding must set the URL before the first start.

## 5. Prior art used for ideas only

| Product | Licence | Read? | Ideas taken |
|---|---|---|---|
| OwnTracks Recorder | GPL-2.0 (per its repo; not re-checked) | Booklet only | `/pub` endpoint path, card lookup per user and device |
| Traccar server | Apache-2.0 | Decoder only | Speed unit conversion, "unknown parameter = attribute" |
| GeoPulse | BSL, AGPL after 4 years | **Not read** | None. Brief forbids copying |
| Commercial family locators | proprietary | Public behaviour only | Group, place alerts, driving report, "bubble" (approximate share) |
| Home Assistant OwnTracks integration | Apache-2.0 | Not read this session | API-05 option: forward OwnTracks messages to HA's webhook |
