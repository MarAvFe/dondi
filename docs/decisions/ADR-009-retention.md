# ADR-009: How long to keep points

- Status: accepted
- Covers: DAT-04, DAT-05, LOC-03, LOC-04, STA-*
- Decided by maintainer: Keep all points forever. Talk about aggregation if storage becomes a problem. (2026-12-04)

## Decision

No purge. DAT-04 moves to later. DAT-05 (aggregates before any purge) stays as a rule for that later time.

## Context

The brief: "Statistics need long history. Calculate and keep aggregates before any purge of raw points."
Old points are the most damaging data if stolen (ADR-003). Aggregates keep most of the value.

## What the server keeps after a purge

| Kept forever | Gives |
|---|---|
| Ride lines (simplified to 20 m) with start, end, distance, max speed | Old routes (LOC-03.4), driving reports |
| Stays and visits | Places, time at places, home statistics |
| Daily statistics per subject | All STA IDs |
| Heatmap cells (about 150 m) per month | Heatmaps (LOC-04.2) |

## Options

| | 6 months | 13 months | 24 months | Never purge |
|---|---|---|---|---|
| Exact replay of old days | 6 months | 1 year + 1 month (same month last year) | 2 years | All |
| Data at risk if stolen | Least | Medium | More | All |
| Disk (4 phones) | ~0.3 GB | ~0.7 GB | ~1.2 GB | +0.6 GB per year |

## Recommendation

**13 months**, per subject, set by each user (a user can choose less). The purge runs monthly and removes one
month partition only after DAT-05.1 passes. Purge starts in M6. No point is removed before then.
