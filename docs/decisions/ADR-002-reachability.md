# ADR-002 (D2): How family phones reach the server

- Status: accepted
- Covers: OPS-05, ACC-02, LOC-01.4, F1, F6, F7
- Decided by maintainer: Option A: Tailscale on each phone. (2026-12-04)

## Decision

Option A. Tailscale ACLs that limit phones to the tracker port are host security, outside this project. [deployment.md](../deployment.md) recommends them.

## Context

- Many home networks have an ISP router that the operator cannot manage. The design assumes that a port forward is not possible.
- With the default Tailscale policy, each device on a tailnet can reach every service on the host.
- The phone app queues points when the server is not reachable (F7). A gap delays data. It does not lose data.

## Options

| | A. Tailscale on each phone | B. VPS relay on the tailnet | C. Tailscale Funnel on the host |
|---|---|---|---|
| Public exposure | None | VPS port 443, public | Host ingest path, public |
| Who can read the traffic | Nobody (WireGuard) | VPS sees plain text, unless OwnTracks payload encryption is on (F6) | Nobody (TLS ends on the host) |
| Extra cost | None | VPS ~USD 4–6 per month | None |
| Extra parts | Tailscale app per phone | A VPS, Caddy, OS updates | A second listener for ingest only |
| Phone setup | Tailscale + OwnTracks | OwnTracks only | OwnTracks only |
| Battery | 1 persistent VPN tunnel. Cost not measured | No extra | No extra |
| Failure modes | User turns the VPN off; Android allows only 1 VPN; OEM battery killers stop it | VPS down; VPS compromised | Funnel down; scanners find the `ts.net` name in certificate logs |
| Fits "API behind Tailscale" | Yes | Yes (relay forwards ingest only) | Yes (Funnel exposes ingest only) |
| Needs the maintainer's stop-and-ask | No | Yes (public port) | Yes (public port) |

Not possible: port forward (see Context). Not recommended: Cloudflare Tunnel (Cloudflare sees plain text, and it is an external service).

## Recommendation

**A, with Tailscale ACLs and Android "Always-on VPN".**

1. Tag family phones `tag:family-phone`. An ACL permits them to reach only the tracker port on the host.
   Without it, phones can reach every service on the host. This is host security, outside this project (2026-12-04).
2. Turn on Android "Always-on VPN" for Tailscale on each phone.
3. Bind the server to `127.0.0.1`. Use `tailscale serve` for HTTPS on the tailnet. No LAN port.
4. DEV-03 finds phones with the VPN off (gaps without a `status` cause).

Fallback: if A fails the test below, use **C** with OwnTracks payload encryption on, after the maintainer approves the public port.
B costs money and adds a server to patch, for no gain over C.

## Assumptions

| ID | Assumption | Cheapest test |
|---|---|---|
| A2 | OwnTracks HTTP mode works through Tailscale with Always-on VPN, with fewer than 2 gaps per week | 1 family phone, 7 days, server log of gaps |
| A3 | Tailscale battery cost is acceptable | Same test. Android battery screen, before and after |
| A4 | Tagged devices can be limited by ACL to one port | Apply the ACL. Try to open another host service from the phone. It must fail |
| A5 | `tailscale serve` works from a Tailscale container (host network) | Serve a test port. Open it from another tailnet device |

Personal plan limits (users, devices) can change. Check the current Tailscale plan page before adding users.
