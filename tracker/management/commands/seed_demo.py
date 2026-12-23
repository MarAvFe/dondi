"""Fill an EMPTY database with two demo users and the synthetic fixture day, to try the dashboard.

Refuses when any user exists, so it can never mix demo data into real data.
"""

import json
import secrets
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from tracker import owntracks, tokens
from tracker.models import Device, Place, Rule, Share, Subject, User

FIXTURE = Path(settings.BASE_DIR) / "tests/fixtures/synthetic_android_day.json"


class Command(BaseCommand):
    help = "Create demo users ana and beto with a synthetic day (empty database only)."

    def handle(self, *args, **opts):
        if User.objects.exists():
            raise CommandError("The database already has users. seed_demo runs only on an empty database.")
        password = secrets.token_urlsafe(9)
        users = {}
        for name, tid in (("ana", "AN"), ("beto", "BE")):
            u = User.objects.create_user(
                name, password=password, display_name=name.capitalize(), phone="+50688880000"
            )
            Subject.objects.create(user=u, owner=u, name=u.display_name, tid=tid)
            users[name] = u
        ana, beto = users["ana"], users["beto"]
        doc = json.loads(FIXTURE.read_text())
        for i, (pname, (lat, lon)) in enumerate(doc["places"].items()):
            kind = "home" if pname == "Casa" else "school"
            Place.objects.create(
                owner=beto, name=pname, kind=kind, lat=lat, lon=lon, radius_m=150, ot_tst=1700000001 + i
            )
        now = timezone.now()
        Share.objects.create(
            subject=ana.subject, receiver=beto, live=True, history=True, alerts=True, starts_at=now
        )
        Share.objects.create(subject=beto.subject, receiver=ana, live=True, starts_at=now)
        Rule.objects.create(
            receiver=beto, subject=ana.subject, kind=Rule.ARRIVE, place=Place.objects.get(name="Escuela")
        )
        secret = tokens.new_secret()
        device = Device.objects.create(
            subject=ana.subject, label="Teléfono de Ana", ot_device="phone", secret_hash=tokens.digest(secret)
        )
        msgs = doc["messages"]
        shift = int(time.time()) - max(m["tst"] for m in msgs if m["_type"] == "location")
        for m in msgs:
            if m["_type"] in ("location", "transition"):
                m["tst"] += shift
                if "created_at" in m:
                    m["created_at"] += shift
            owntracks.handle(device, json.dumps(m).encode())
        bsecret = tokens.new_secret()
        bdev = Device.objects.create(
            subject=beto.subject,
            label="Teléfono de Beto",
            ot_device="phone",
            secret_hash=tokens.digest(bsecret),
        )
        owntracks.handle(
            bdev,
            json.dumps(
                {
                    "_type": "location",
                    "lat": 9.9630,
                    "lon": -84.0650,
                    "tst": int(time.time()) - 900,
                    "acc": 15,
                    "batt": 64,
                }
            ).encode(),
        )
        self.stdout.write(f"Demo users: ana and beto, password {password}")
        self.stdout.write(f"Ana's phone secret (for tools/replay.py --user ana --device phone): {secret}")
