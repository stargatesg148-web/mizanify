"""Focused tests for TASK 002C — Case Management & Human Review Workflow.

20 scenarios: caseworker access, cross-org isolation, beneficiary isolation,
internal-note privacy, assignment/reassignment + history, valid/invalid status
transitions + history, unauthorized changes, note creation/access, timeline,
queue filtering, search/pagination, and regression of request/household/service.
"""
from fastapi.testclient import TestClient  # noqa: F401

from app.main import app  # noqa: F401


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _make_service(client, seed, admin_key, org_key):
    r = client.post("/api/v1/services", headers=_auth(seed["tokens"][admin_key]),
                    json={"name": "Case Service", "category": "Food assistance", "organization_id": seed[org_key]})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    client.post(f"/api/v1/services/{sid}/publish", headers=_auth(seed["tokens"][admin_key]))
    return sid


def _make_request(client, seed, ben_key, service_id, desc="I need assistance for my family this month."):
    r = client.post("/api/v1/requests", headers=_auth(seed["tokens"][ben_key]),
                    json={"service_id": service_id, "need_description": desc})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    s = client.post(f"/api/v1/requests/{rid}/submit", headers=_auth(seed["tokens"][ben_key]))
    assert s.status_code == 200, s.text
    return rid


def _org1_case(client, seed):
    sid = _make_service(client, seed, "admin1", "org1")
    return _make_request(client, seed, "ben1", sid)


def _org2_case(client, seed):
    sid = _make_service(client, seed, "admin2", "org2")
    return _make_request(client, seed, "ben3", sid)


# 1. Authorized caseworker views permitted cases
def test_caseworker_views_permitted_cases(client, seed):
    rid = _org1_case(client, seed)
    r = client.get("/api/v1/requests", headers=_auth(seed["tokens"]["cw1"]))
    assert r.status_code == 200
    assert any(x["id"] == rid for x in r.json()["items"])


# 2. Caseworker cannot access another organization's case
def test_caseworker_cross_org_denied(client, seed):
    rid2 = _org2_case(client, seed)
    r = client.get(f"/api/v1/requests/{rid2}", headers=_auth(seed["tokens"]["cw1"]))
    assert r.status_code == 404


# 3. Beneficiary cannot access another beneficiary's case
def test_beneficiary_cross_access_denied(client, seed):
    rid1 = _org1_case(client, seed)
    r = client.get(f"/api/v1/requests/{rid1}", headers=_auth(seed["tokens"]["ben2"]))
    assert r.status_code == 404


# 4. Internal notes are not exposed to beneficiaries
def test_internal_notes_hidden_from_beneficiary(client, seed):
    rid = _org1_case(client, seed)
    n = client.post(f"/api/v1/requests/{rid}/notes", headers=_auth(seed["tokens"]["cw1"]),
                    json={"content": "secret internal", "is_internal": True})
    assert n.status_code == 201
    detail = client.get(f"/api/v1/requests/{rid}", headers=_auth(seed["tokens"]["ben1"])).json()
    assert all(not x["is_internal"] for x in detail.get("case_notes", []))
    notes = client.get(f"/api/v1/requests/{rid}/notes", headers=_auth(seed["tokens"]["ben1"])).json()
    assert all(not x["is_internal"] for x in notes)
    tl = client.get(f"/api/v1/requests/{rid}/timeline", headers=_auth(seed["tokens"]["ben1"])).json()
    assert all(not e["is_internal"] for e in tl)


# 5. Authorized assignment succeeds
def test_authorized_assignment(client, seed):
    rid = _org1_case(client, seed)
    r = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]),
                   json={"assigned_worker_id": seed["cw1"], "reason": "Initial triage"})
    assert r.status_code == 200, r.text
    assert r.json()["assigned_worker_id"] == seed["cw1"]


# 6. Unauthorized assignment fails (caseworker cannot assign)
def test_unauthorized_assignment(client, seed):
    rid = _org1_case(client, seed)
    r = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["cw1"]),
                   json={"assigned_worker_id": seed["cw1"]})
    assert r.status_code == 403


# 7. Cross-organization assignment fails
def test_cross_org_assignment_fails(client, seed):
    rid = _org1_case(client, seed)
    r = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]),
                   json={"assigned_worker_id": seed["cw2"]})
    assert r.status_code == 400


# 8. Authorized reassignment succeeds
def test_authorized_reassignment(client, seed):
    rid = _org1_case(client, seed)
    client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"]})
    r2 = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"], "reason": "reassign"})
    assert r2.status_code == 200


# 9. Assignment history is recorded
def test_assignment_history_recorded(client, seed):
    rid = _org1_case(client, seed)
    client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"], "reason": "triage"})
    detail = client.get(f"/api/v1/requests/{rid}", headers=_auth(seed["tokens"]["sup1"])).json()
    hist = detail.get("assignment_history", [])
    assert len(hist) >= 1
    assert hist[0]["assigned_by"] == seed["sup1"]
    assert hist[0]["created_at"]


# 10. Valid status transition succeeds
def test_valid_status_transition(client, seed):
    rid = _org1_case(client, seed)
    client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"]})
    r = client.put(f"/api/v1/requests/{rid}/status", headers=_auth(seed["tokens"]["cw1"]),
                   json={"status": "under_verification", "reason": "reviewing"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "under_verification"


# 11. Invalid status transition is rejected
def test_invalid_status_transition(client, seed):
    rid = _org1_case(client, seed)  # submitted
    r = client.put(f"/api/v1/requests/{rid}/status", headers=_auth(seed["tokens"]["cw1"]),
                   json={"status": "closed"})
    assert r.status_code == 400


# 12. Status history records actor and timestamps
def test_status_history_records_actor(client, seed):
    rid = _org1_case(client, seed)
    client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"]})
    client.put(f"/api/v1/requests/{rid}/status", headers=_auth(seed["tokens"]["cw1"]), json={"status": "under_verification", "reason": "r"})
    detail = client.get(f"/api/v1/requests/{rid}", headers=_auth(seed["tokens"]["sup1"])).json()
    hist = detail.get("status_history", [])
    assert any(h["new_status"] == "under_verification" and h["changed_by"] == seed["cw1"] and h["created_at"] for h in hist)


# 13. Unauthorized status changes are rejected
def test_unauthorized_status_change(client, seed):
    rid = _org1_case(client, seed)
    r = client.put(f"/api/v1/requests/{rid}/status", headers=_auth(seed["tokens"]["ben1"]),
                   json={"status": "under_verification"})
    assert r.status_code in (400, 403)


# 14. Internal note creation works
def test_internal_note_creation(client, seed):
    rid = _org1_case(client, seed)
    r = client.post(f"/api/v1/requests/{rid}/notes", headers=_auth(seed["tokens"]["cw1"]),
                    json={"content": "internal note", "is_internal": True})
    assert r.status_code == 201
    assert r.json()["is_internal"] is True


# 15. Unauthorized internal note access is denied
def test_unauthorized_note_access(client, seed):
    rid = _org1_case(client, seed)
    r = client.post(f"/api/v1/requests/{rid}/notes", headers=_auth(seed["tokens"]["ben1"]),
                    json={"content": "x", "is_internal": True})
    assert r.status_code == 403


# 16. Case timeline contains expected events
def test_case_timeline_events(client, seed):
    rid = _org1_case(client, seed)
    client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"]})
    client.put(f"/api/v1/requests/{rid}/status", headers=_auth(seed["tokens"]["cw1"]), json={"status": "under_verification"})
    client.post(f"/api/v1/requests/{rid}/notes", headers=_auth(seed["tokens"]["cw1"]), json={"content": "n", "is_internal": True})
    tl = client.get(f"/api/v1/requests/{rid}/timeline", headers=_auth(seed["tokens"]["cw1"])).json()
    types = {e["type"] for e in tl}
    assert {"created", "assignment", "status", "note"}.issubset(types)


# 17. Case queue filtering works
def test_queue_filtering(client, seed):
    rid = _org1_case(client, seed)
    client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"]})
    mine = client.get("/api/v1/requests", headers=_auth(seed["tokens"]["cw1"]), params={"assigned_to_me": True}).json()
    assert any(x["id"] == rid for x in mine["items"])
    unassigned = client.get("/api/v1/requests", headers=_auth(seed["tokens"]["cw1"]), params={"unassigned": True}).json()
    assert all(x["id"] != rid for x in unassigned["items"])


# 18. Search and pagination work
def test_search_and_pagination(client, seed):
    rid = _org1_case(client, seed)
    r = client.get("/api/v1/requests", headers=_auth(seed["tokens"]["cw1"]),
                   params={"search": "REQ-", "page": 1, "page_size": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["page_size"] == 1
    assert body["total"] >= 1
    assert body["total_pages"] >= 1


# 19. Existing beneficiary request submission still works
def test_request_submission_regression(client, seed):
    sid = _make_service(client, seed, "admin1", "org1")
    r = client.post("/api/v1/requests", headers=_auth(seed["tokens"]["ben1"]),
                    json={"service_id": sid, "need_description": "Need help with rent this month."})
    assert r.status_code == 201
    rid = r.json()["id"]
    s = client.post(f"/api/v1/requests/{rid}/submit", headers=_auth(seed["tokens"]["ben1"]))
    assert s.status_code == 200
    assert s.json()["status"] == "submitted"


# 20. Existing household and service functionality remains intact
def test_household_and_service_intact(client, seed):
    h = client.get("/api/v1/households/me", headers=_auth(seed["tokens"]["ben1"]))
    assert h.status_code == 200
    s = client.get("/api/v1/services", headers=_auth(seed["tokens"]["ben1"]))
    assert s.status_code == 200
    assert "items" in s.json()