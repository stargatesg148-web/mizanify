"""LAN-004 regression: concurrent AssistanceRequest creation must never collide
on request_number (count+1 generation race). Isolated pytest DB via conftest.
"""
import re
import threading

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.models import User, AssistanceRequest
from app.schemas import AssistanceRequestCreate
from app.services.request_service import AssistanceRequestService

NUM_RE = re.compile(r"^REQ-\d{4}-(\d{6})$")


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def svc_setup(client, seed):
    r = client.post("/api/v1/services", headers=_auth(seed["tokens"]["admin1"]),
                    json={"name": "LAN004 Svc", "category": "food",
                          "organization_id": seed["org1"], "availability": "available"})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert client.post(f"/api/v1/services/{sid}/publish",
                       headers=_auth(seed["tokens"]["admin1"])).status_code == 200
    return {"service_id": sid, "ben_id": seed["ben1"]}


def _create_one(service_id, ben_id, idx, results, lock):
    db = SessionLocal()
    try:
        ben = db.query(User).filter(User.id == ben_id).first()
        svc = AssistanceRequestService(db)
        req = svc.create_request(
            AssistanceRequestCreate(service_id=service_id,
                                    need_description=f"LAN-004 concurrent {idx}"),
            ben)
        with lock:
            results.append(("ok", req.request_number))
    except Exception as e:  # noqa: BLE001 - record for assertion
        with lock:
            results.append(("err", f"{type(e).__name__}: {e}"))
    finally:
        db.close()


def _run_concurrent(service_id, ben_id, n=10):
    results, lock = [], threading.Lock()
    threads = [threading.Thread(target=_create_one, args=(service_id, ben_id, i, results, lock))
               for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def _db_numbers():
    db = SessionLocal()
    try:
        return [r.request_number for r in
                db.query(AssistanceRequest.request_number).all()]
    finally:
        db.close()


# Test A - concurrent creation: 10 threads, all succeed, numbers unique
def test_concurrent_creation_10(svc_setup):
    results = _run_concurrent(svc_setup["service_id"], svc_setup["ben_id"], 10)
    oks = [v for k, v in results if k == "ok"]
    errs = [v for k, v in results if k == "err"]
    assert errs == [], f"concurrent creates failed: {errs}"
    assert len(oks) == 10
    assert len(set(oks)) == 10, f"duplicate request numbers: {oks}"
    assert set(_db_numbers()) == set(oks)


# Test B - repeated concurrency: 5 rounds of 10, unique across all rounds
def test_repeated_concurrency_5_rounds(svc_setup):
    all_numbers = []
    for _ in range(5):
        results = _run_concurrent(svc_setup["service_id"], svc_setup["ben_id"], 10)
        errs = [v for k, v in results if k == "err"]
        assert errs == [], f"concurrent round failed: {errs}"
        all_numbers += [v for k, v in results if k == "ok"]
    assert len(all_numbers) == 50
    assert len(set(all_numbers)) == 50
    assert set(_db_numbers()) == set(all_numbers)


# Test C - sequential creation keeps the existing numbering format/behavior
def test_sequential_creation_format(svc_setup):
    db = SessionLocal()
    try:
        ben = db.query(User).filter(User.id == svc_setup["ben_id"]).first()
        svc = AssistanceRequestService(db)
        numbers = []
        for i in range(10):
            r = svc.create_request(
                AssistanceRequestCreate(service_id=svc_setup["service_id"],
                                        need_description=f"LAN-004 sequential {i}"), ben)
            numbers.append(r.request_number)
    finally:
        db.close()
    suffixes = []
    for n in numbers:
        m = NUM_RE.match(n)
        assert m, f"unexpected request_number format: {n}"
        suffixes.append(int(m.group(1)))
    assert suffixes == list(range(1, 11)), suffixes


# Test D - deliberate unique collision: bounded retry recovers, session usable
def test_collision_retry_recovers_and_session_usable(svc_setup, monkeypatch):
    db = SessionLocal()
    try:
        ben = db.query(User).filter(User.id == svc_setup["ben_id"]).first()
        svc = AssistanceRequestService(db)
        first = svc.create_request(
            AssistanceRequestCreate(service_id=svc_setup["service_id"],
                                    need_description="LAN-004 first"), ben)
        taken = first.request_number
    finally:
        db.close()

    original = AssistanceRequestService.generate_request_number
    calls = {"n": 0}

    def colliding_once(self):
        calls["n"] += 1
        if calls["n"] == 1:
            return taken  # deliberate collision on first attempt
        return original(self)

    monkeypatch.setattr(AssistanceRequestService, "generate_request_number", colliding_once)
    db = SessionLocal()
    try:
        ben = db.query(User).filter(User.id == svc_setup["ben_id"]).first()
        svc = AssistanceRequestService(db)
        second = svc.create_request(
            AssistanceRequestCreate(service_id=svc_setup["service_id"],
                                    need_description="LAN-004 retry"), ben)
        assert second.request_number != taken
        # session still usable after the rollback/retry cycle
        assert db.query(AssistanceRequest).filter(
            AssistanceRequest.id == second.id).first() is not None
    finally:
        db.close()
    assert set(_db_numbers()) == {taken, second.request_number}


# Test D2 - persistent collision: bounded attempts then IntegrityError (never
# silently swallowed, never infinite), DB unchanged, session usable after.
def test_persistent_collision_is_bounded_and_raises(svc_setup, monkeypatch):
    db = SessionLocal()
    try:
        ben = db.query(User).filter(User.id == svc_setup["ben_id"]).first()
        svc = AssistanceRequestService(db)
        first = svc.create_request(
            AssistanceRequestCreate(service_id=svc_setup["service_id"],
                                    need_description="LAN-004 first"), ben)
        taken = first.request_number
    finally:
        db.close()

    monkeypatch.setattr(AssistanceRequestService, "generate_request_number",
                        lambda self: taken)
    db = SessionLocal()
    try:
        ben = db.query(User).filter(User.id == svc_setup["ben_id"]).first()
        svc = AssistanceRequestService(db)
        with pytest.raises(IntegrityError):
            svc.create_request(
                AssistanceRequestCreate(service_id=svc_setup["service_id"],
                                        need_description="LAN-004 doomed"), ben)
        # session usable after rollback; nothing extra persisted
        assert db.query(AssistanceRequest).count() == 1
    finally:
        db.close()
