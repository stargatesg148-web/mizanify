"""TASK 003A — End-to-End Integration & Workflow Validation.

Fully synthetic two-organization matrix. Exercises the complete journey:
Beneficiary -> Request -> Household -> Caseworker review -> Additional info ->
Beneficiary response -> Needs assessment -> Informational matching ->
Human review -> Closure, plus cross-org security, role/privacy, and consistency.
Uses the isolated temp DB from conftest (never the operational DB).
"""
import pytest
from fastapi.testclient import TestClient  # noqa: F401

from app.main import app  # noqa: F401
from app.db.session import SessionLocal
from app.core.security import get_password_hash
from app.models import User, UserRole


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, email, password="Passw0rd!"):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture()
def matrix(client, seed):
    # Add a second-organization supervisor (B-Supervisor) directly in the test DB.
    db = SessionLocal()
    try:
        sup2 = User(email="sup2@example.com", full_name="B Supervisor", full_name_en="B Supervisor",
                    role=UserRole.SUPERVISOR, organization_id=seed["org2"], is_active=True,
                    is_verified=True, hashed_password=get_password_hash("Passw0rd!"))
        db.add(sup2)
        db.commit()
        sup2_id = sup2.id
    finally:
        db.close()
    tokens = dict(seed["tokens"])
    tokens["sup2"] = _login(client, "sup2@example.com")
    return {
        "orgA": seed["org1"], "orgB": seed["org2"],
        "A": {"ben": tokens["ben1"], "cw": tokens["cw1"], "sup": tokens["sup1"], "admin": tokens["admin1"],
              "ben_id": seed["ben1"], "cw_id": seed["cw1"], "sup_id": seed["sup1"], "admin_id": seed["admin1"]},
        "B": {"ben": tokens["ben3"], "cw": tokens["cw2"], "sup": tokens["sup2"], "admin": tokens["admin2"],
              "ben_id": seed["ben3"], "cw_id": seed["cw2"], "sup_id": sup2_id, "admin_id": seed["admin2"]},
        "platform": tokens["platform"],
    }


def _service(client, admin_token, org_id, category="food", availability="unknown", publish=True, archive=False, suspend=False):
    r = client.post("/api/v1/services", headers=_auth(admin_token),
                    json={"name": f"Svc {category}", "category": category, "organization_id": org_id, "availability": availability})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    if publish:
        assert client.post(f"/api/v1/services/{sid}/publish", headers=_auth(admin_token)).status_code == 200
    if suspend:
        assert client.post(f"/api/v1/services/{sid}/suspend", headers=_auth(admin_token)).status_code == 200
    if archive:
        assert client.post(f"/api/v1/services/{sid}/archive", headers=_auth(admin_token)).status_code == 200
    return sid


def _request(client, ben_token, service_id, desc="Synthetic need description for integration testing."):
    r = client.post("/api/v1/requests", headers=_auth(ben_token), json={"service_id": service_id, "need_description": desc})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    s = client.post(f"/api/v1/requests/{rid}/submit", headers=_auth(ben_token))
    assert s.status_code == 200 and s.json()["status"] == "submitted", s.text
    return rid


def _household(client, ben_token):
    r = client.get("/api/v1/households/me", headers=_auth(ben_token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _build_workflow_A(client, m):
    A = m["A"]
    # Stage 1: household + family member
    hid = _household(client, A["ben"])
    fm = client.post(f"/api/v1/households/{hid}/members", headers=_auth(A["ben"]),
                     json={"full_name": "A Member", "family_relationship": "child", "has_disability": False, "is_dependent": True})
    assert fm.status_code == 201, fm.text
    # Stage 2: request (published food service + draft/suspended/archived for matching)
    _service(client, A["admin"], m["orgA"], category="food", availability="available")
    _service(client, A["admin"], m["orgA"], category="food", publish=False)               # draft
    _service(client, A["admin"], m["orgA"], category="food", publish=True, suspend=True)   # suspended
    _service(client, A["admin"], m["orgA"], category="food", publish=True, archive=True)   # archived
    sid = _service(client, A["admin"], m["orgA"], category="food", availability="limited")
    rid = _request(client, A["ben"], sid)
    # Stage 3: assign
    asg = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(A["sup"]),
                     json={"assigned_worker_id": A["cw_id"], "reason": "triage"})
    assert asg.status_code == 200, asg.text
    # Stage 4: initial review -> under verification, internal note + additional info
    rv = client.put(f"/api/v1/requests/{rid}/status", headers=_auth(A["cw"]),
                    json={"status": "under_verification", "reason": "initial review"})
    assert rv.status_code == 200, rv.text
    note = client.post(f"/api/v1/requests/{rid}/notes", headers=_auth(A["cw"]),
                       json={"content": "internal synthetic note", "is_internal": True})
    assert note.status_code == 201
    info = client.post(f"/api/v1/requests/{rid}/additional-info", headers=_auth(A["cw"]),
                       json={"field_name": "income", "description": "Please provide income details"})
    assert info.status_code == 201, info.text
    iid = info.json()["id"]
    # Stage 5: beneficiary response
    resp = client.put(f"/api/v1/additional-info/{iid}/respond", headers=_auth(A["ben"]), json={"response": "Synthetic income info"})
    assert resp.status_code == 200, resp.text
    # Stage 6: assessment with varied states
    payload = {"organization_id": m["orgA"], "household_id": hid, "request_id": rid, "needs": [
        {"category": "food", "source": "beneficiary", "status": "reported", "description": "reports food need"},
        {"category": "shelter", "source": "verified", "status": "confirmed", "description": "staff verified housing"},
        {"category": "health", "source": "unknown", "status": "unknown"},
        {"category": "education", "source": "beneficiary", "status": "reported", "missing_info": "school records"},
        {"category": "protection", "source": "beneficiary", "status": "needs_clarification"},
    ]}
    a = client.post("/api/v1/assessments", headers=_auth(A["cw"]), json=payload)
    assert a.status_code == 201, a.text
    aid = a.json()["id"]
    sub = client.post(f"/api/v1/assessments/{aid}/submit", headers=_auth(A["cw"]))
    assert sub.status_code == 200 and sub.json()["status"] == "in_review"
    return {"hid": hid, "rid": rid, "aid": aid, "sid": sid, "iid": iid}


# 1. Full workflow A (stages 1-8) + closure + audit
def test_e2e_workflow_A_full(client, matrix):
    m = matrix
    A = m["A"]
    h = _build_workflow_A(client, m)
    rid, aid, hid = h["rid"], h["aid"], h["hid"]

    # Stage 7: informational matching
    matches = client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(A["cw"]))
    assert matches.status_code == 200
    cats = {x["category"] for x in matches.json()}
    assert "food" in cats
    for x in matches.json():
        assert x["status"] == "published"
        assert "eligibility" not in x and "score" not in x and "priority" not in x
    # only 'limited' availability service is published+active (others draft/suspended/archived)
    assert all(x["availability"] in ("available", "limited") for x in matches.json())

    # Stage 8: human review + closure
    rev = client.post(f"/api/v1/assessments/{aid}/review", headers=_auth(A["sup"]),
                      json={"reviewer_comments": "Synthetic human review complete", "outcome": "completed"})
    assert rev.status_code == 200 and rev.json()["status"] == "completed"
    s1 = client.put(f"/api/v1/requests/{rid}/status", headers=_auth(A["sup"]), json={"status": "under_human_review", "reason": "ready"})
    assert s1.status_code == 200
    s2 = client.put(f"/api/v1/requests/{rid}/status", headers=_auth(A["sup"]), json={"status": "closed", "reason": "closed after review"})
    assert s2.status_code == 200 and s2.json()["status"] == "closed"

    # assignment history + status history + audit
    detail = client.get(f"/api/v1/requests/{rid}", headers=_auth(A["sup"])).json()
    assert detail["assigned_worker_id"] == A["cw_id"]
    assert len(detail["assignment_history"]) >= 1
    assert any(x["new_status"] == "closed" for x in detail["status_history"])
    tl = client.get(f"/api/v1/requests/{rid}/timeline", headers=_auth(A["cw"])).json()
    assert {"created", "assignment", "status", "note", "additional_info"}.issubset({e["type"] for e in tl})


# 2. Independent workflow B
def test_workflow_B_independent(client, matrix):
    m = matrix
    B = m["B"]
    hid = _household(client, B["ben"])
    sid = _service(client, B["admin"], m["orgB"], category="cash", availability="unknown")
    rid = _request(client, B["ben"], sid)
    asg = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(B["sup"]), json={"assigned_worker_id": B["cw_id"]})
    assert asg.status_code == 200
    a = client.post("/api/v1/assessments", headers=_auth(B["cw"]),
                    json={"organization_id": m["orgB"], "household_id": hid, "request_id": rid,
                          "needs": [{"category": "cash", "source": "beneficiary", "status": "reported"}]})
    assert a.status_code == 201
    # B data accessible to B, not to A
    assert client.get(f"/api/v1/requests/{rid}", headers=_auth(B["cw"])).status_code == 200
    assert client.get(f"/api/v1/requests/{rid}", headers=_auth(m["A"]["cw"])).status_code == 404
    assert client.get(f"/api/v1/assessments/{a.json()['id']}", headers=_auth(B["sup"])).status_code == 200


# 3. Cross-organization security (10 attempts)
def test_cross_org_security(client, matrix):
    m = matrix
    A, B = m["A"], m["B"]
    ha = _build_workflow_A(client, m)
    # B workflow
    hidB = _household(client, B["ben"])
    sidB = _service(client, B["admin"], m["orgB"], category="cash")
    ridB = _request(client, B["ben"], sidB)
    aB = client.post("/api/v1/assessments", headers=_auth(B["cw"]),
                     json={"organization_id": m["orgB"], "household_id": hidB, "request_id": ridB, "needs": []}).json()["id"]

    def denied(r):
        assert r.status_code in (403, 404), r.text

    denied(client.get(f"/api/v1/requests/{ridB}", headers=_auth(A["ben"])))               # 1 A ben reads B request
    denied(client.get(f"/api/v1/households/{ha['hid']}", headers=_auth(B["ben"])))        # 2 B ben reads A household
    denied(client.get(f"/api/v1/requests/{ridB}", headers=_auth(A["cw"])))                # 3 A cw reads B case
    denied(client.put(f"/api/v1/requests/{ha['rid']}/status", headers=_auth(B["cw"]), json={"status": "closed"}))  # 4 B cw updates A case
    denied(client.post(f"/api/v1/assessments/{aB}/review", headers=_auth(A["sup"]), json={"reviewer_comments": "x", "outcome": "completed"}))  # 5 A sup reviews B assessment
    denied(client.patch(f"/api/v1/services/{ha['sid']}", headers=_auth(B["admin"]), json={"name": "Hijack"}))  # 6 B admin modifies A service
    denied(client.get(f"/api/v1/requests/{ridB}/notes", headers=_auth(A["cw"])))          # 7 A user reads B internal notes
    denied(client.get(f"/api/v1/assessments/{aB}/history", headers=_auth(A["cw"])))       # 8 A user retrieves B assessment history
    denied(client.put(f"/api/v1/requests/{ridB}/assign", headers=_auth(A["sup"]), json={"assigned_worker_id": A["cw_id"]}))  # 9 A sup assigns B case
    denied(client.get(f"/api/v1/requests/{ha['rid']}/timeline", headers=_auth(B["cw"])))  # 10 B user accesses A timeline


# 4. Role and privacy
def test_role_and_privacy(client, matrix):
    m = matrix
    A = m["A"]
    h = _build_workflow_A(client, m)
    rid, aid = h["rid"], h["aid"]
    # beneficiary cannot see internal notes (detail + notes + timeline)
    detail = client.get(f"/api/v1/requests/{rid}", headers=_auth(A["ben"])).json()
    assert all(not n["is_internal"] for n in detail["case_notes"])
    assert all(not e["is_internal"] for e in client.get(f"/api/v1/requests/{rid}/timeline", headers=_auth(A["ben"])).json())
    # beneficiary cannot assign
    assert client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(A["ben"]), json={"assigned_worker_id": A["cw_id"]}).status_code == 403
    # caseworker cannot review (supervisor-only)
    assert client.post(f"/api/v1/assessments/{aid}/review", headers=_auth(A["cw"]), json={"reviewer_comments": "x", "outcome": "completed"}).status_code == 403
    # beneficiary cannot read staff assessment
    assert client.get(f"/api/v1/assessments/{aid}", headers=_auth(A["ben"])).status_code == 404
    # unassigned queue only in authorized queue
    unassigned = client.get("/api/v1/requests", headers=_auth(A["cw"]), params={"unassigned": True}).json()
    assert all(x["assigned_worker_id"] is None for x in unassigned["items"])
    # error responses do not leak stack traces
    r = client.get("/api/v1/requests/999999", headers=_auth(A["cw"]))
    assert r.status_code == 404 and "Traceback" not in r.text


# 5. Data consistency and referential integrity
def test_data_consistency(client, matrix):
    m = matrix
    A = m["A"]
    h = _build_workflow_A(client, m)
    hid, rid, aid = h["hid"], h["rid"], h["aid"]
    req = client.get(f"/api/v1/requests/{rid}", headers=_auth(A["sup"])).json()
    assert req["beneficiary_id"] == A["ben_id"]
    assert req["organization_id"] == m["orgA"]
    hh = client.get(f"/api/v1/households/{hid}", headers=_auth(A["sup"])).json()
    assert hh["organization_id"] == m["orgA"]
    assert all(mem["household_id"] == hid for mem in hh["members"])
    a = client.get(f"/api/v1/assessments/{aid}", headers=_auth(A["sup"])).json()
    assert a["household_id"] == hid and a["request_id"] == rid
    # revision preserved
    rev = client.post(f"/api/v1/assessments/{aid}/revise", headers=_auth(A["cw"])).json()
    assert rev["revision"] == 2 and rev["revision_of_id"] == aid
    old = client.get(f"/api/v1/assessments/{aid}", headers=_auth(A["sup"])).json()
    assert old["status"] == "superseded"
    # no duplicate household for the beneficiary
    assert client.get("/api/v1/households/me", headers=_auth(A["ben"])).json()["id"] == hid
    # matches use only same-org published services
    for mt in client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(A["sup"])).json():
        assert mt["status"] == "published"