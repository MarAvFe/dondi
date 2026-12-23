# Architecture decisions

One file per decision that is expensive to change. Each ADR has options, trade-offs, a recommendation and a
"Decided by maintainer" field. The field stays empty until the maintainer answers. Small choices go to
[../DECISIONS.md](../DECISIONS.md).

| ADR | Decision | Recommendation | Decided |
|---|---|---|---|
| [001](ADR-001-scope.md) | D1 Scope | Parallel first, replace the commercial service at a measured gate | Parallel; change only after the gate (2026-12-04) |
| [002](ADR-002-reachability.md) | D2 Reachability | Tailscale on each phone, ACL to one port, Always-on VPN | Tailscale on each phone (2026-12-04) |
| [003](ADR-003-host.md) | D3 Host | Home server, LUKS file volume for tracker data, encrypted backups | No encryption work; encrypted `DATA_DIR` is a setup option (2026-12-04) |
| [004](ADR-004-transport.md) | D4 Transport | HTTP for v1 | HTTP (2026-12-04) |
| [005](ADR-005-stack.md) | D5 Stack | Python, Django + GeoDjango, PostgreSQL + PostGIS | Django + SQLite (2026-12-04) |
| [006](ADR-006-backups.md) | D6 Backups | Nightly to the second site (append-only), weekly to the cloud, monthly restore test | Second site nightly, cloud copy weekly, restore test monthly (2026-12-04) |
| [007](ADR-007-alerts.md) | D7 Alerts | Self-hosted ntfy on the tailnet, plus OwnTracks transitions | In-app silent + self-hosted ntfy; dashboard always (2026-12-04) |
| [008](ADR-008-maps.md) | Map tiles | Self-hosted PMTiles; Street View as a link only | Local PMTiles (2026-12-04) |
| [009](ADR-009-retention.md) | Point retention | 13 months, aggregates kept forever | Keep all points (2026-12-04) |

COM-03 (SOS) gets ADR-010 in M7, after the examination that the requirement asks for.
