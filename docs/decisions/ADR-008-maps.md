# ADR-008: Map tiles and Street View

- Status: accepted
- Covers: LOC-01, LOC-03, LOC-04, LOC-07, LOC-09, P-2
- Decided by maintainer: Option A, with the one-time extract download approved. (2026-12-04)

## Decision

Option A.

## Context

Each map view asks for tiles. A tile request tells the tile host which area the viewer looks at. When a
parent looks at a child's location, the tile host learns that area. P-2 forbids external calls without approval.

## Options

| | A. Self-hosted vector tiles (Protomaps PMTiles) | B. OpenStreetMap tile servers | C. Commercial tiles (MapTiler and others) |
|---|---|---|---|
| External call while in use | None | Each map view | Each map view, with an API key |
| One-time download | Yes: Costa Rica (and region) extract, tens to a few hundred MB | No | No |
| Cost | None | None (usage policy limits) | Free tier, then paid |
| Areas outside the extract | Blank at high zoom | Full world | Full world |
| Licence notes | OSM data ODbL: show attribution | Same | Provider terms |

## Recommendation

**A.** One file served by the app from the encrypted volume. MapLibre GL JS reads it with the PMTiles plugin
(both BSD-licensed). Fonts and sprites are local too. Add a world extract at low zoom for travel.

Street View (LOC-09): a plain link only. The server makes no call. Google gets the location only if the user clicks.

## Needs approval

- One download of a PMTiles extract (Costa Rica + Central America) from the Protomaps builds. Question Q6.
- The Street View link opens Google with a location (user action only).
