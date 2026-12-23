#!/usr/bin/env python3
"""Send a fixture day to a running server, as the phone would, with times moved to now.

Usage: python3 tools/replay.py <fixture.json> --url http://127.0.0.1:8470 --user ana --secret <device secret>
       [--device phone] [--speed 0]

Use it against a local or test server. Stdlib only.
"""

import argparse
import base64
import json
import time
import urllib.request
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fixture")
    ap.add_argument("--url", default="http://127.0.0.1:8470")
    ap.add_argument("--user", required=True)
    ap.add_argument("--secret", required=True)
    ap.add_argument("--device", default="phone")
    ap.add_argument("--speed", type=float, default=0, help="seconds to wait between messages")
    a = ap.parse_args()
    doc = json.loads(Path(a.fixture).read_text())
    msgs = doc["messages"] if isinstance(doc, dict) else doc
    last = max(m["tst"] for m in msgs if m.get("_type") == "location")
    shift = int(time.time()) - last
    auth = base64.b64encode(f"{a.user}:{a.secret}".encode()).decode()
    for m in msgs:
        if m.get("_type") in ("location", "transition"):
            m = {
                **m,
                "tst": m["tst"] + shift,
                **({"created_at": m["created_at"] + shift} if "created_at" in m else {}),
            }
        req = urllib.request.Request(  # noqa: S310 - the operator gives the URL
            f"{a.url.rstrip('/')}/pub",
            data=json.dumps(m).encode(),
            headers={"Authorization": f"Basic {auth}", "X-Limit-U": a.user, "X-Limit-D": a.device,
                     "Content-Type": "application/json"},
        )  # fmt: skip
        with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 - the operator gives the URL
            answer = json.loads(r.read() or b"[]")
        print(
            m["_type"],
            r.status,
            [x.get("_type") + ("/" + x["action"] if "action" in x else "") for x in answer],
        )
        time.sleep(a.speed)


if __name__ == "__main__":
    main()
