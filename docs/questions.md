# Questions

## Answered (2026-12-04)

| ID | Question | Answer |
|---|---|---|
| Q1 | Project name | Rename. Working name `tracklytics`; can still change |
| Q2 | Scope (ADR-001) | Run in parallel with the commercial service |
| Q3 | Tailscale on phones (ADR-002) | Yes. Phone ACLs are host security, outside this project |
| Q4 | Encrypted volume (ADR-003) | No work now. A setup option, not a development task |
| Q5 | Retention (ADR-009) | Keep all points. Talk about aggregation if storage becomes a problem |
| Q6 | Map extract download (ADR-008) | Yes |
| Q7 | Who uses it | Adults only. Android first |
| Q8 | Home Assistant | Not yet. It will run on the same host |
| Q9 | Encrypted cloud backup copy (ADR-006) | Yes |
| Q10 | Self-hosted ntfy (ADR-007) | Yes |
| Q11 | HTTP; Django (ADR-004, ADR-005) | Yes. Database: any; SQLite chosen |

## Answered (2026-12-04, second round)

- Q13: the maintainer approved the pilot deploy, the map download and `tailscale serve`.
- Q14: option A (2026-12-05). The server sets move mode during a ride (DRV-07).

## Open

| ID | Question | Default | Blocks |
|---|---|---|---|
| Q12 | Final product name (see DECISIONS.md for the clash with an Android analytics library) | `dondi` (chosen 2026-12-06) | Nothing |

### Q14 options (answered)

| | A. Server sends `setConfiguration` | B. Automation app on the phone | C. Own phone app (later) |
|---|---|---|---|
| How | The server sees speed > 15 km/h and sends `monitoring: 2`; after 5 min still, `monitoring: 1` | Tasker or MacroDroid sends the `CHANGE_MONITORING` intent on car Bluetooth or "in vehicle" (research F8) | The app changes mode itself |
| Phone setting | `remoteConfiguration` on | None in OwnTracks | New app |
| Risk | A server that someone takes over can send any setting, also a new server URL | The automation app needs permissions | Large work |
| Start of a ride | Late: the server sees the movement only after the first 500 m | At once | At once |

Answered: option A. The old rule "the server never sends `setConfiguration`" now has one exception: the `monitoring` key (DECISIONS).

