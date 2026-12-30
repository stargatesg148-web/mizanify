"""Focused tests for TASK 002B — Institutional Service Catalogue.

Covers: creation, editing, publish/suspend/archive, invalid transitions,
requirements CRUD, beneficiary visibility of published services, draft denial,
unauthorized admin operations, cross-org read/update isolation, search/filter,
categories, and existing request regression.
"""
from fastapi.testclient import TestClient  # noqa: F401 (fixture type helper)

from app.main import app  # noqa: F401


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _svc_payload(seed, **over):
    data = {
        "name": "Test Service",
        "name_en": "Test Service",
        "description": "A test service",
        "category": "Food assistance",
        "organization_id": seed["org1"],
        "availability": "unknown",
    }
    data.update(over)
    return data


def _create(client, seed, **over):
    return client.post("/api/v1/services", headers=_auth(seed["tokens"]["admin1"]), json=_svc_payload(seed, **over))


def _publish(client, seed, sid):
    return client.post(f"/api/v1/services/{sid}/publish", headers=_auth(seed["tokens"]["admin1"]))


# 1. Service creation
def test_service_creation(client, seed):
    r = _create(client, seed)
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["status"] == "draft"
    assert s["is_active"] is False
    assert s["service_code"]
    assert s["created_by"] == seed["admin1"]
    assert s["organization_id"] == seed["org1"]


# 2. Service editing
def test_service_editing(client, seed):
    sid = _create(client, seed).json()["id"]
    r = client.patch(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["admin1"]),
                     json={"name": "Updated Name", "department": "Relief Dept", "coverage_area": "Riyadh"})
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Updated Name"
    assert r.json()["department"] == "Relief Dept"


# 3. Publishing
def test_publish(client, seed):
    sid = _create(client, seed).json()["id"]
    r = _publish(client, seed, sid)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "published"
    assert r.json()["is_active"] is True


# 4. Suspension
def test_suspend(client, seed):
    sid = _create(client, seed).json()["id"]
    _publish(client, seed, sid)
    r = client.post(f"/api/v1/services/{sid}/suspend", headers=_auth(seed["tokens"]["admin1"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "suspended"
    assert r.json()["is_active"] is False


# 5. Archival
def test_archive(client, seed):
    sid = _create(client, seed).json()["id"]
    _publish(client, seed, sid)
    r = client.post(f"/api/v1/services/{sid}/archive", headers=_auth(seed["tokens"]["admin1"]))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "archived"
    # Archived services remain retrievable for historical reference (admin)
    g = client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["admin1"]))
    assert g.status_code == 200
    assert g.json()["status"] == "archived"


# 6. Invalid lifecycle transitions
def test_invalid_transitions(client, seed):
    sid = _create(client, seed).json()["id"]
    # draft -> suspend is invalid
    r = client.post(f"/api/v1/services/{sid}/suspend", headers=_auth(seed["tokens"]["admin1"]))
    assert r.status_code == 400
    # publish then archive then publish is invalid
    _publish(client, seed, sid)
    client.post(f"/api/v1/services/{sid}/archive", headers=_auth(seed["tokens"]["admin1"]))
    r2 = _publish(client, seed, sid)
    assert r2.status_code == 400


# 7. Requirements creation and retrieval
def test_requirements_crud(client, seed):
    sid = _create(client, seed).json()["id"]
    payload = {"title": "National ID", "title_en": "National ID", "requirement_type": "document",
               "is_required": True, "display_order": 1, "description": "Copy of ID"}
    c = client.post(f"/api/v1/services/{sid}/requirements", headers=_auth(seed["tokens"]["admin1"]), json=payload)
    assert c.status_code == 201, c.text
    rid = c.json()["id"]
    lst = client.get(f"/api/v1/services/{sid}/requirements", headers=_auth(seed["tokens"]["admin1"])).json()
    assert any(x["id"] == rid for x in lst)
    u = client.put(f"/api/v1/services/{sid}/requirements/{rid}", headers=_auth(seed["tokens"]["admin1"]),
                   json={"title": "Updated ID", "is_required": False})
    assert u.status_code == 200
    assert u.json()["is_required"] is False
    d = client.delete(f"/api/v1/services/{sid}/requirements/{rid}", headers=_auth(seed["tokens"]["admin1"]))
    assert d.status_code == 200


# 8. Beneficiary visibility of published services
def test_beneficiary_sees_published(client, seed):
    sid = _create(client, seed).json()["id"]
    _publish(client, seed, sid)
    lst = client.get("/api/v1/services", headers=_auth(seed["tokens"]["ben1"])).json()
    assert any(x["id"] == sid for x in lst["items"])
    g = client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["ben1"]))
    assert g.status_code == 200
    # requirements visible to beneficiary
    r = client.get(f"/api/v1/services/{sid}/requirements", headers=_auth(seed["tokens"]["ben1"]))
    assert r.status_code == 200


# 9. Beneficiary denial for drafts
def test_beneficiary_draft_denied(client, seed):
    sid = _create(client, seed).json()["id"]  # draft
    g = client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["ben1"]))
    assert g.status_code == 404
    lst = client.get("/api/v1/services", headers=_auth(seed["tokens"]["ben1"])).json()
    assert all(x["id"] != sid for x in lst["items"])


# 10. Unauthorized administrative operations
def test_unauthorized_admin(client, seed):
    # beneficiary cannot create
    r = client.post("/api/v1/services", headers=_auth(seed["tokens"]["ben1"]), json=_svc_payload(seed))
    assert r.status_code == 403
    # caseworker cannot create
    r2 = client.post("/api/v1/services", headers=_auth(seed["tokens"]["cw1"]), json=_svc_payload(seed))
    assert r2.status_code == 403
    # supervisor cannot create
    r3 = client.post("/api/v1/services", headers=_auth(seed["tokens"]["sup1"]), json=_svc_payload(seed))
    assert r3.status_code == 403


# 11. Cross-organization read isolation
def test_cross_org_read_isolation(client, seed):
    sid = _create(client, seed).json()["id"]
    _publish(client, seed, sid)
    # org2 caseworker / beneficiary / admin cannot read org1 service
    assert client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["cw2"])).status_code == 404
    assert client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["ben3"])).status_code == 404
    assert client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["admin2"])).status_code == 404
    # org1 caseworker can read
    assert client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["cw1"])).status_code == 200


# 12. Cross-organization update isolation
def test_cross_org_update_isolation(client, seed):
    sid = _create(client, seed).json()["id"]
    r = client.patch(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["admin2"]), json={"name": "Hijack"})
    assert r.status_code == 403
    r2 = client.post(f"/api/v1/services/{sid}/publish", headers=_auth(seed["tokens"]["admin2"]))
    assert r2.status_code == 403
    # platform admin can update cross-org
    r3 = client.patch(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["platform"]), json={"name": "Platform Edit"})
    assert r3.status_code == 200


# 13. Search and filtering + categories
def test_search_and_filtering(client, seed):
    _create(client, seed, name="Food Basket", category="Food assistance")
    _create(client, seed, name="Rent Support", category="Shelter and housing")
    # search
    r = client.get("/api/v1/services", headers=_auth(seed["tokens"]["admin1"]), params={"search": "Food"})
    assert r.status_code == 200
    names = [x["name"] for x in r.json()["items"]]
    assert "Food Basket" in names and "Rent Support" not in names
    # category filter
    r2 = client.get("/api/v1/services", headers=_auth(seed["tokens"]["admin1"]), params={"category": "Shelter and housing"})
    cats = [x["category"] for x in r2.json()["items"]]
    assert all(c == "Shelter and housing" for c in cats)
    # categories endpoint
    cats_resp = client.get("/api/v1/service-categories", headers=_auth(seed["tokens"]["ben1"]))
    assert cats_resp.status_code == 200
    assert len(cats_resp.json()) >= 10
    # admin can add a category; beneficiary cannot
    add = client.post("/api/v1/service-categories", headers=_auth(seed["tokens"]["admin1"]), json={"name": "Custom", "name_en": "Custom"})
    assert add.status_code == 201
    denied = client.post("/api/v1/service-categories", headers=_auth(seed["tokens"]["ben1"]), json={"name": "Nope"})
    assert denied.status_code == 403


# 14. Existing request-related regression
def test_request_regression(client, seed):
    sid = _create(client, seed).json()["id"]
    _publish(client, seed, sid)
    r = client.post("/api/v1/requests", headers=_auth(seed["tokens"]["ben1"]),
                    json={"service_id": sid, "need_description": "I need assistance with food for my family this month."})
    assert r.status_code == 201, r.text
    # service still retrievable after request creation
    g = client.get(f"/api/v1/services/{sid}", headers=_auth(seed["tokens"]["ben1"]))
    assert g.status_code == 200