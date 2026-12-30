"""Focused tests for TASK 002A — Household profiles & family management.

Covers: household retrieval/init, update, add/edit/deactivate member,
beneficiary self-access, cross-household denial, cross-organization isolation,
unauthorized modification, persistence after reload, and legacy regression.
"""
from fastapi.testclient import TestClient

from app.main import app


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _me_id(client, token):
    r = client.get("/api/v1/households/me", headers=_auth(token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _member_payload(**over):
    data = {
        "full_name": "Test Member",
        "family_relationship": "child",
        "is_dependent": True,
        "has_disability": False,
        "support_needs": "Education support",
        "notes": "sample note",
    }
    data.update(over)
    return data


# 1. Household retrieval + initialization
def test_household_retrieval_and_initialization(client, seed):
    token = seed["tokens"]["ben1"]
    r = client.get("/api/v1/households/me", headers=_auth(token))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["household_reference"].startswith("HH-")
    assert data["primary_beneficiary_id"] == seed["ben1"]
    assert data["record_status"] == "active"
    hid = data["id"]
    # Idempotent: second call returns the same household (no duplicate)
    r2 = client.get("/api/v1/households/me", headers=_auth(token))
    assert r2.status_code == 200
    assert r2.json()["id"] == hid


# 2. Household update + persistence
def test_household_update(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    payload = {
        "contact_phone": "0500000000",
        "contact_email": "ben1@example.com",
        "city": "Riyadh",
        "district": "Al-Malaz",
        "household_size": 5,
        "housing_type": "rented",
        "housing_status": "stable",
        "living_conditions": "Adequate ventilation, no hazards",
        "information_status": "confirmed",
    }
    r = client.put(f"/api/v1/households/{hid}", headers=_auth(token), json=payload)
    assert r.status_code == 200, r.text
    r2 = client.get(f"/api/v1/households/{hid}", headers=_auth(token))
    d = r2.json()
    assert d["city"] == "Riyadh"
    assert d["household_size"] == 5
    assert d["information_status"] == "confirmed"
    assert d["housing_status"] == "stable"


# 3. Add family member
def test_add_family_member(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    r = client.post(f"/api/v1/households/{hid}/members", headers=_auth(token), json=_member_payload())
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["household_id"] == hid
    # POP-003: household members are independent persons; they no longer
    # inherit the head's login account as user_id (None = no linked account).
    assert m["user_id"] is None
    assert m["organization_id"] == seed["org1"]
    assert m["member_status"] == "active"
    lst = client.get(f"/api/v1/households/{hid}/members", headers=_auth(token)).json()
    assert any(x["id"] == m["id"] for x in lst)


# 4. Edit family member
def test_edit_family_member(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    m = client.post(f"/api/v1/households/{hid}/members", headers=_auth(token), json=_member_payload()).json()
    r = client.put(
        f"/api/v1/households/{hid}/members/{m['id']}",
        headers=_auth(token),
        json={"full_name": "Renamed Member", "support_needs": "Updated needs"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["full_name"] == "Renamed Member"
    assert r.json()["support_needs"] == "Updated needs"


# 5. Deactivate family member (soft)
def test_deactivate_family_member(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    m = client.post(f"/api/v1/households/{hid}/members", headers=_auth(token), json=_member_payload()).json()
    r = client.delete(f"/api/v1/households/{hid}/members/{m['id']}", headers=_auth(token))
    assert r.status_code == 200, r.text
    active = client.get(f"/api/v1/households/{hid}/members", headers=_auth(token)).json()
    assert all(x["id"] != m["id"] for x in active)
    all_members = client.get(
        f"/api/v1/households/{hid}/members?include_inactive=true", headers=_auth(token)
    ).json()
    match = [x for x in all_members if x["id"] == m["id"]]
    assert len(match) == 1
    assert match[0]["member_status"] == "inactive"


# 6. Beneficiary can access own household
def test_beneficiary_access_own_household(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    r = client.get(f"/api/v1/households/{hid}", headers=_auth(token))
    assert r.status_code == 200
    assert r.json()["id"] == hid


# 7. Beneficiary denied another household (ID manipulation)
def test_beneficiary_denied_other_household(client, seed):
    hid1 = _me_id(client, seed["tokens"]["ben1"])
    r = client.get(f"/api/v1/households/{hid1}", headers=_auth(seed["tokens"]["ben2"]))
    assert r.status_code == 403


# 8. Cross-organization access denied (same-org allowed)
def test_cross_org_access_denied(client, seed):
    hid1 = _me_id(client, seed["tokens"]["ben1"])
    # org2 caseworker cannot view org1 household
    r = client.get(f"/api/v1/households/{hid1}", headers=_auth(seed["tokens"]["cw2"]))
    assert r.status_code == 403
    # org1 caseworker can view org1 household
    r2 = client.get(f"/api/v1/households/{hid1}", headers=_auth(seed["tokens"]["cw1"]))
    assert r2.status_code == 200


# 9. Unauthorized modification denied
def test_unauthorized_modification_denied(client, seed):
    hid1 = _me_id(client, seed["tokens"]["ben1"])
    # other beneficiary cannot modify
    r = client.put(f"/api/v1/households/{hid1}", headers=_auth(seed["tokens"]["ben2"]), json={"city": "X"})
    assert r.status_code == 403
    # caseworker is read-only for household
    r2 = client.put(f"/api/v1/households/{hid1}", headers=_auth(seed["tokens"]["cw1"]), json={"city": "X"})
    assert r2.status_code == 403
    # org admin within same org may modify
    r3 = client.put(f"/api/v1/households/{hid1}", headers=_auth(seed["tokens"]["admin1"]), json={"city": "Riyadh"})
    assert r3.status_code == 200


# 10. Unauthorized member modification denied (cross-household)
def test_unauthorized_member_modification(client, seed):
    hid1 = _me_id(client, seed["tokens"]["ben1"])
    m = client.post(f"/api/v1/households/{hid1}/members", headers=_auth(seed["tokens"]["ben1"]), json=_member_payload()).json()
    r = client.put(
        f"/api/v1/households/{hid1}/members/{m['id']}",
        headers=_auth(seed["tokens"]["ben2"]),
        json={"full_name": "Hacked"},
    )
    assert r.status_code == 403


# 11. Data persistence after reload (fresh client, same DB)
def test_data_persistence_after_reload(client, seed):
    token = seed["tokens"]["ben1"]
    hid = _me_id(client, token)
    client.post(f"/api/v1/households/{hid}/members", headers=_auth(token), json=_member_payload())
    # Simulate an application reload with a brand new client instance
    with TestClient(app) as fresh:
        d = fresh.get("/api/v1/households/me", headers=_auth(token)).json()
        assert d["id"] == hid
        members = fresh.get(f"/api/v1/households/{hid}/members", headers=_auth(token)).json()
        assert len(members) >= 1


# 12. Unauthenticated access denied
def test_unauthenticated_access_denied(client, seed):
    r = client.get("/api/v1/households/me")
    assert r.status_code == 401


# 13. Legacy family endpoints regression (still functional, soft-deactivate)
def test_legacy_family_endpoints_regression(client, seed):
    token = seed["tokens"]["ben1"]
    r = client.get("/api/v1/beneficiary/family", headers=_auth(token))
    assert r.status_code == 200
    c = client.post(
        "/api/v1/beneficiary/family",
        headers=_auth(token),
        json={"full_name": "Legacy Member", "family_relationship": "sibling", "has_disability": False, "is_dependent": False},
    )
    assert c.status_code == 201, c.text
    mid = c.json()["id"]
    u = client.put(f"/api/v1/beneficiary/family/{mid}", headers=_auth(token), json={"full_name": "Legacy Updated"})
    assert u.status_code == 200
    d = client.delete(f"/api/v1/beneficiary/family/{mid}", headers=_auth(token))
    assert d.status_code == 200
    assert d.json()["message"] == "Family member deactivated"
    members = client.get("/api/v1/beneficiary/family", headers=_auth(token)).json()
    match = [x for x in members if x["id"] == mid]
    assert len(match) == 1
    assert match[0]["member_status"] == "inactive"