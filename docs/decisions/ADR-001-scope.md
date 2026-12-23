# ADR-001 (D1): Commercial service replacement or parallel logger

- Status: accepted
- Covers: all IDs; the cut-over gate in [plan.md](../plan.md)
- Decided by maintainer: Parallel: run next to the existing commercial service. Replace it only after the gate. (2026-12-04)

## Decision

Run in parallel. The gate conditions below decide a later change. SOS is not a core function until the app passes resilience tests in production.

## Context

The brief lists functions of a full replacement. Before, the maintainer said: keep the commercial service for emergencies.
Such a service gives crash detection and SOS. This server cannot give them before the custom app (LATER-01, LATER-05).

## Options

| | A. Full replacement now | B. Parallel logger, permanent | C. Parallel first, replace at a gate |
|---|---|---|---|
| What runs on phones | OwnTracks only | OwnTracks + the commercial app | Both until the gate, then OwnTracks (+ the commercial app for SOS, optional) |
| Battery | 1 tracker | 2 trackers, always | 2 trackers for some months |
| Emergency cover | Lost until LATER-01/05 | Kept | Kept until the gate. The maintainer decides then |
| Data in the commercial service | Stops | Continues | Stops at the gate |
| Risk if this server fails | Family has no tracking | Low | Low before the gate |
| Scope of v1 | Must be complete before start | Logger is enough | Grows to the gate |

## Recommendation

**C.** Start in parallel. Replace the commercial service when these gate conditions are true for 30 days:

1. Each family phone has fewer than 2 gaps per week (DEV-03 data).
2. Arrival and departure alerts arrive within 2 min for 95 % of crossings (LOC-05).
3. No privacy defect is open (CTL-01.3 matrix passes).
4. A restore test passed in the last 30 days (OPS-03).
5. Each adult user said "yes" to the change.

Keep the commercial service for SOS only if the maintainer wants emergency cover before LATER-05.

## Consequences

- The design does not need SOS or crash detection for v1.
- Battery use is higher during the parallel period. DEV-03 reports must not blame OwnTracks for it.
- Optional: export the history of the commercial service before the change. Some services offer no bulk export. A data request may work. Not tested.

## Assumptions

| ID | Assumption | Cheapest test |
|---|---|---|
| A1 | OwnTracks and the commercial app run together on one phone without conflict | 1 phone, 7 days, compare battery use and gaps |
