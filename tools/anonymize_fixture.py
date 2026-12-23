#!/usr/bin/env python3
"""Move a raw phone capture into the fake area so it can be committed (CONSTRAINTS C-11).

Usage: python3 tools/anonymize_fixture.py tests/fixtures/raw/day.json tests/fixtures/android_day.json

The input is a JSON list of OwnTracks messages, or {"messages": [...]}. The whole capture moves by one offset,
so distances and shapes stay true for the rule tests. It also drops SSID, BSSID and _id, and rewrites topics.
It refuses to write if the capture is larger than the fake area: cut it into shorter pieces instead.
The output path must not exist (the tool never overwrites).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from check_fixtures import FAKE_BOX, coords

DROP = {"SSID", "BSSID", "_id"}


def move(node, dlat, dlon):
    if isinstance(node, dict):
        out = {k: move(v, dlat, dlon) for k, v in node.items() if k not in DROP}
        if "lat" in out and "lon" in out:
            out["lat"], out["lon"] = round(out["lat"] + dlat, 6), round(out["lon"] + dlon, 6)
        if "topic" in out:
            out["topic"] = "owntracks/ana/phone"
        return out
    if isinstance(node, list):
        if len(node) == 2 and all(isinstance(v, int | float) and not isinstance(v, bool) for v in node):
            return [round(node[0] + dlat, 6), round(node[1] + dlon, 6)]
        return [move(v, dlat, dlon) for v in node]
    return node


def main(src: str, dst: str) -> int:
    out = Path(dst)
    if out.exists():
        sys.exit(f"{dst} exists; pick a new name")
    doc = json.loads(Path(src).read_text())
    if isinstance(doc, list):
        doc = {"messages": doc}
    points = [(lat, lon) for _, lat, lon in coords(doc)]
    lats, lons = [p[0] for p in points], [p[1] for p in points]
    span_lat, span_lon = max(lats) - min(lats), max(lons) - min(lons)
    box_lat, box_lon = FAKE_BOX["lat"][1] - FAKE_BOX["lat"][0], FAKE_BOX["lon"][1] - FAKE_BOX["lon"][0]
    if span_lat > box_lat or span_lon > box_lon:
        sys.exit("capture is larger than the fake area; split it into shorter rides")
    dlat = sum(FAKE_BOX["lat"]) / 2 - (max(lats) + min(lats)) / 2
    dlon = sum(FAKE_BOX["lon"]) / 2 - (max(lons) + min(lons)) / 2
    doc = move(doc, dlat, dlon)
    doc["note"] = "Real capture moved into the fake area by tools/anonymize_fixture.py."
    out.write_text(json.dumps(doc, indent=1) + "\n")
    print(f"wrote {dst}: {len(points)} coordinates moved")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
