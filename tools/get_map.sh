#!/usr/bin/env bash
# Download the base map once (ADR-008): a Costa Rica cut of the Protomaps daily OpenStreetMap build.
# You run this by hand; the app never downloads anything. Needs the `pmtiles` CLI (go-pmtiles,
# https://github.com/protomaps/go-pmtiles/releases) on PATH. Size for Costa Rica: about 100-200 MB.
#
# Usage: tools/get_map.sh [YYYYMMDD]     (default: 3 days ago; builds appear daily, some days are missing)
# Change the area with BBOX=minlon,minlat,maxlon,maxlat (default: Costa Rica with a margin).
set -euo pipefail
cd "$(dirname "$0")/.."
DATA_DIR="${DATA_DIR:-${DATA_DIR_HOST:-./data}}"
BBOX="${BBOX:--86.2,7.9,-82.4,11.4}"
DAY="${1:-$(date -d '3 days ago' +%Y%m%d)}"
OUT="$DATA_DIR/map.pmtiles"
command -v pmtiles >/dev/null || { echo "Install go-pmtiles first: https://github.com/protomaps/go-pmtiles/releases"; exit 1; }
mkdir -p "$DATA_DIR"
if [ -e "$OUT" ]; then
  mv "$OUT" "$OUT.$(date +%Y%m%d%H%M%S).old"   # keep the old map; delete it yourself when the new one works
fi
pmtiles extract "https://build.protomaps.com/$DAY.pmtiles" "$OUT.part" --bbox="$BBOX"
mv "$OUT.part" "$OUT"
pmtiles show "$OUT" | head -20
echo "Map ready: $OUT. Reload the dashboard."
