#!/usr/bin/env python3
"""CONSTRAINTS C-11: every coordinate in a committed fixture lies inside the fake area.

Raw phone captures stay in git-ignored tests/fixtures/raw/. tools/anonymize_fixture.py moves a capture into
this box before it is committed. Stdlib only.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Fake area: around Tibás. Synthetic and shifted points go here, so no real home is in git.
# Changing it means re-running anonymize_fixture.py on every committed fixture.
FAKE_BOX = {"lat": (9.925, 9.995), "lon": (-84.11, -84.02)}


def coords(node, path="$"):
    if isinstance(node, dict):
        if "lat" in node and "lon" in node:
            yield path, node["lat"], node["lon"]
        for key, value in node.items():
            yield from coords(value, f"{path}.{key}")
    elif isinstance(node, list):
        if len(node) == 2 and all(isinstance(v, int | float) and not isinstance(v, bool) for v in node):
            yield path, node[0], node[1]
        for i, value in enumerate(node):
            yield from coords(value, f"{path}[{i}]")


def inside(lat, lon):
    return FAKE_BOX["lat"][0] <= lat <= FAKE_BOX["lat"][1] and FAKE_BOX["lon"][0] <= lon <= FAKE_BOX["lon"][1]


def main() -> int:
    bad, seen = [], 0
    for path in sorted((ROOT / "tests/fixtures").glob("*.json")):
        for where, lat, lon in coords(json.loads(path.read_text())):
            seen += 1
            if not inside(lat, lon):
                bad.append(f"C-11 {path.name} {where}: {lat}, {lon} is outside the fake area")
    for line in bad:
        print(line)
    print(f"check_fixtures: {seen} coordinates, {len(bad)} outside the fake area")
    return 1 if bad or seen == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
