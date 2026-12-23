import base64
import json
import time
from pathlib import Path

import pytest
from django.utils import timezone

from tracker import tokens
from tracker.models import Device, Place, Share, Subject, User

FIXTURES = Path(__file__).parent / "fixtures"


def load_day(name="synthetic_android_day.json", end=None):
    """Fixture messages with every timestamp moved so the last point is `end` (default: now)."""
    doc = json.loads((FIXTURES / name).read_text())
    msgs = doc["messages"]
    last = max(m["tst"] for m in msgs if "tst" in m and m["_type"] == "location")
    shift = int(end if end is not None else time.time()) - last
    for m in msgs:
        for key in ("tst", "created_at"):
            if key in m and m["_type"] in ("location", "transition"):
                m[key] += shift
    return doc


@pytest.fixture
def make_user(db):
    def make(username, **kw):
        user = User.objects.create_user(username=username, password="clave-larga-123", **kw)
        Subject.objects.create(user=user, owner=user, name=username.capitalize(), tid=username[:2].upper())
        return user

    return make


@pytest.fixture
def ana(make_user):
    return make_user("ana", phone="+50688887777")


@pytest.fixture
def beto(make_user):
    return make_user("beto")


@pytest.fixture
def phone(ana):
    """Ana's phone and its secret."""
    secret = tokens.new_secret()
    device = Device.objects.create(
        subject=ana.subject, label="Teléfono", ot_device="phone", secret_hash=tokens.digest(secret)
    )
    return device, secret


def headers(username, secret, device="phone"):
    auth = base64.b64encode(f"{username}:{secret}".encode()).decode()
    return {"HTTP_AUTHORIZATION": f"Basic {auth}", "HTTP_X_LIMIT_U": username, "HTTP_X_LIMIT_D": device}


@pytest.fixture
def post(client, phone):
    _, secret = phone

    def send(msg, **extra):
        body = msg if isinstance(msg, bytes) else json.dumps(msg).encode()
        return client.post(
            "/pub", body, content_type="application/json", **{**headers("ana", secret), **extra}
        )

    return send


def share(subject, receiver, **scopes):
    return Share.objects.create(subject=subject, receiver=receiver, starts_at=timezone.now(), **scopes)


def place(owner, name="Escuela", lat=9.9700, lon=-84.0500, radius_m=150, **kw):
    tst = 1700000000 + Place.objects.count() + 1
    return Place.objects.create(owner=owner, name=name, lat=lat, lon=lon, radius_m=radius_m, ot_tst=tst, **kw)


def location(lat, lon, tst=None, **kw):
    return {
        "_type": "location",
        "lat": lat,
        "lon": lon,
        "tst": int(tst or time.time()),
        "acc": 10,
        "tid": "AN",
        **kw,
    }
