# ADR-004 (D4): HTTP or MQTT for version 1

- Status: accepted
- Covers: LOC-01, LOC-05, COM-02, DEV-03
- Decided by maintainer: HTTP for v1. (2026-12-04)

## Decision

HTTP for v1.

## Context

The phone app supports both. Findings F1, F4 and F7 show that HTTP mode can carry friends, places and commands
in the POST response.

## Options

| | HTTP | MQTT |
|---|---|---|
| Containers | App + database | App + database + broker (Mosquitto) |
| Live data to phones | At the next POST of that phone | At once (subscription) |
| "Ask for a location now" (COM-02.2) | Waits for the next POST of the target phone (≤ 15 min, the ping) | At once |
| Offline detection | Gap rule (DEV-03) | Broker LWT, plus gap rule |
| Phone connections | 1 request per point | 1 persistent connection (keepalive) next to the Tailscale tunnel |
| Server code | Stateless POST handler | Broker ACL per user, a subscriber process, retained message cleanup |
| Privacy control | Server builds each response from shares | Broker ACLs must copy the share rules. Two places to keep correct |

## Recommendation

**HTTP for v1.** It has one fewer container and one place for share checks. The cost: phones see
others with up to 15 min delay when stationary, and "ask now" waits for the next POST.

Design the receive code with no HTTP detail inside the domain code. Then MQTT is an added adapter in v2,
if the family needs "ask now".

## Assumptions

| ID | Assumption | Cheapest test |
|---|---|---|
| A8 | A stationary phone in significant mode posts at least each 15 min (ping) | 1 phone on a desk for 2 h; count `t=p` points |
