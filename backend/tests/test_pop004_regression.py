"""POP-004 regression tests: legacy duplicate prevention + head-once counting.

Uses tests/conftest.py fixtures (isolated temp SQLite DB; production
mizanify.db and shared manual_test.db are never touched).
"""
from datetime import datetime

from app.db.session import SessionLocal
from app.models import FamilyMember, Household, User
from app.services.population_service import PopulationService


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _me_id(client, token):
    r = client.get("/api/v1/households/me", headers=_auth(token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _payload(**over):
    data = {
        "full_name": "Dup Person",
        "family_relationship": "child",
        "date_of_birth": "2015-01-01T00:00:00",
        "gender": "female",
        "is_dependent": True,
        "has_disability": False,
    }
    data.update(over)
    return data


# 1. Legacy household-member creation must use PopulationService identity
# validation: normalized name + exact DOB (+compatible gender) duplicates
# within the organization are HTTP 409; name alone is NOT a duplicate.
def test_legacy_household_member_duplicate_name_dob_blocked(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    r = client.post(f"/api/v1/households/{hid}/members", headers=_auth(token), json=_payload())
    assert r.status_code == 201, r.text
    # Same normalized name + same DOB + same gender -> duplicate
    r2 = client.post(
        f"/api/v1/households/{hid}/members", headers=_auth(token),
        json=_payload(full_name=" dup  PERSON "))
    assert r2.status_code == 409, r2.text
    # Same name, different DOB -> allowed (name alone never blocks)
    r3 = client.post(
        f"/api/v1/households/{hid}/members", headers=_auth(token),
        json=_payload(date_of_birth="2016-02-02T00:00:00"))
    assert r3.status_code == 201, r3.text
    # Unknown DOB + same normalized name + compatible gender within the
    # same household -> duplicate
    r4 = client.post(
        f"/api/v1/households/{hid}/members", headers=_auth(token),
        json=_payload(full_name="NoDob Twin", date_of_birth=None, gender="male"))
    assert r4.status_code == 201, r4.text
    r5 = client.post(
        f"/api/v1/households/{hid}/members", headers=_auth(token),
        json=_payload(full_name="nodob twin", date_of_birth=None, gender="male"))
    assert r5.status_code == 409, r5.text


# 2. Legacy /beneficiary/family creation duplicate prevention + national_id.
def test_legacy_beneficiary_family_duplicate_blocked(client, seed):
    token = seed["tokens"]["ben1"]
    r = client.post("/api/v1/beneficiary/family", headers=_auth(token),
                    json=_payload(national_id="NID-100"))
    assert r.status_code == 201, r.text
    # Duplicate name + DOB
    r2 = client.post("/api/v1/beneficiary/family", headers=_auth(token),
                     json=_payload(full_name="DUP PERSON", gender="female"))
    assert r2.status_code == 409, r2.text
    # Duplicate national_id (different name/DOB) still blocked
    r3 = client.post("/api/v1/beneficiary/family", headers=_auth(token),
                     json=_payload(full_name="Other Person",
                                   date_of_birth="2010-05-05T00:00:00",
                                   national_id="NID-100"))
    assert r3.status_code == 409, r3.text


# 3. Legacy member updates: duplicate identity blocked with 409 (self
# excluded), updating a member keeping its own identity allowed.
def test_legacy_member_update_duplicate_blocked_self_excluded(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    a = client.post(f"/api/v1/households/{hid}/members", headers=_auth(token),
                    json=_payload(full_name="Alpha Person",
                                  date_of_birth="2014-03-03T00:00:00",
                                  national_id="NID-A")).json()
    b = client.post(f"/api/v1/households/{hid}/members", headers=_auth(token),
                    json=_payload(full_name="Beta Person",
                                  date_of_birth="2012-04-04T00:00:00",
                                  gender="male", national_id="NID-B")).json()
    # Update B onto A's identity -> 409
    r = client.put(f"/api/v1/households/{hid}/members/{b['id']}", headers=_auth(token),
                   json={"full_name": "alpha person",
                         "date_of_birth": "2014-03-03T00:00:00", "gender": "female"})
    assert r.status_code == 409, r.text
    # Update B keeping its own identity (self-exclusion) -> 200
    r2 = client.put(f"/api/v1/households/{hid}/members/{b['id']}", headers=_auth(token),
                    json={"full_name": "Beta Person",
                          "date_of_birth": "2012-04-04T00:00:00", "gender": "male",
                          "support_needs": "unchanged identity"})
    assert r2.status_code == 200, r2.text
    # Update B national_id onto A's -> 409 (not 500)
    r3 = client.put(f"/api/v1/households/{hid}/members/{b['id']}", headers=_auth(token),
                    json={"national_id": "NID-A"})
    assert r3.status_code == 409, r3.text
    # Legacy beneficiary/family update path behaves the same
    r4 = client.put(f"/api/v1/beneficiary/family/{b['id']}", headers=_auth(token),
                    json={"full_name": "ALPHA PERSON",
                          "date_of_birth": "2014-03-03T00:00:00", "gender": "female"})
    assert r4.status_code == 409, r4.text
    r5 = client.put(f"/api/v1/beneficiary/family/{b['id']}", headers=_auth(token),
                    json={"full_name": "Beta Renamed"})
    assert r5.status_code == 200, r5.text
    assert a["id"] != b["id"]


# 4. Breakdown: head counted exactly once even when the head also has a
# linked FamilyMember person record in the household (membership branch).
def test_breakdown_head_linked_person_counted_once(client, seed):
    db = SessionLocal()
    try:
        svc = PopulationService(db)
        admin = db.query(User).filter(User.email == "admin1@example.com").first()
        ben1 = db.query(User).filter(User.email == "ben1@example.com").first()
        hh = svc.create_household(
            admin, head_user_id=ben1.id,
            initial_members=[{"full_name": "Head Person", "linked_user_id": ben1.id}])
        bd = svc.get_breakdown(admin, hh.id)
        assert bd["named_head"] == 1
        assert bd["named_members"] == 0
        assert bd["total"] == 1
    finally:
        db.close()


# 5. Breakdown legacy fallback (no membership-history rows): the head's own
# linked person record must not be double-counted alongside the head.
def test_breakdown_legacy_fallback_head_person_not_double_counted(client, seed):
    db = SessionLocal()
    try:
        svc = PopulationService(db)
        admin = db.query(User).filter(User.email == "admin1@example.com").first()
        ben1 = db.query(User).filter(User.email == "ben1@example.com").first()
        hh = Household(household_reference="HH-LEGACY-POP004",
                       primary_beneficiary_id=ben1.id,
                       organization_id=seed["org1"])
        db.add(hh)
        db.flush()
        db.add_all([
            FamilyMember(user_id=ben1.id, organization_id=seed["org1"],
                         household_id=hh.id, full_name="Head Own Record",
                         date_of_birth=datetime(1990, 1, 1), gender="male",
                         member_status="active"),
            FamilyMember(user_id=None, organization_id=seed["org1"],
                         household_id=hh.id, full_name="Spouse Person",
                         date_of_birth=datetime(1992, 1, 1), gender="female",
                         member_status="active"),
        ])
        db.commit()
        bd = svc.get_breakdown(admin, hh.id)
        assert bd["named_head"] == 1
        assert bd["named_members"] == 1
        assert bd["total"] == 2
    finally:
        db.close()
