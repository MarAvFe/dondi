# ADR-007 (D7): Alert delivery

- Status: accepted
- Covers: LOC-05–08, DEV-02, DEV-03, DRV-01, COM-03, OPS-03
- Decided by maintainer: Self-hosted ntfy for push, plus silent alerts in the OwnTracks app. Never the public ntfy.sh. (2026-12-04)

## Decision

Channels in order: (1) silent in-app alerts in OwnTracks (transitions in the POST response) where the alert kind fits; (2) push through a self-hosted ntfy, if the admin set `NTFY_URL`; (3) the dashboard alert list, always. No public push service. Email (SMTP) is a later channel. Where no channel fits, the alert stays silent in the dashboard.

## Context

- A home server often uses the public `ntfy.sh` for host alerts. That is acceptable only for text with no location data.
- An alert text such as "Ana salió del colegio 13:02" is location data. On `ntfy.sh` it goes to a third party.
- Home Assistant is not a requirement. Question Q8.
- The phone app shows notifications for transitions of other users that the POST response carries (F1).

## Options

| | A. Self-hosted ntfy on the host (tailnet) | B. `ntfy.sh` with no location in the text | C. Home Assistant companion app | D. OwnTracks app only |
|---|---|---|---|---|
| Third party sees content | No | Sees timing, not place | No (if HA is self-hosted). Push uses Google FCM in the store build | No |
| Extra container | 1 (shared service) | 0 | HA itself | 0 |
| Delivery time | Seconds (phone keeps a websocket over Tailscale) | Seconds | Seconds | At the next POST of the receiving phone (≤ 15 min) |
| Extra app on phones | ntfy | ntfy | HA companion | None |
| Battery | 1 more persistent connection. Cost not measured | Uses FCM, low | Uses FCM | None |

## Recommendation

**A for alerts, plus D as a free second channel.**

- Run ntfy as a service on the host, outside this compose file. Grafana can move to it later.
- Each user has an ntfy account and a private topic. The tracker holds one publish token.
- The text is in Spanish and holds the place name. It holds no coordinates.
- The server also puts transitions in POST responses (D) when the receiver has an alerts share.
- Use `ntfy.sh` only for host alerts with no location data.
- Home Assistant: v2 consumer (API-05), not an alert channel.

## Assumptions

| ID | Assumption | Cheapest test |
|---|---|---|
| A12 | The ntfy Android app with a self-hosted server and no FCM gets messages within 30 s through Tailscale, with acceptable battery cost | 1 phone, 3 days, 10 test messages per day |
