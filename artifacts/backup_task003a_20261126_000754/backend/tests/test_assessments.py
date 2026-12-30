"""Focused tests for TASK 002D — Needs Assessment & Cross-Module Integration.

26 scenarios: creation/authorization, linkage, cross-org isolation, draft update,
lifecycle, revisions/history, source/verification distinction, unknown handling,
missing/conflicting info, beneficiary privacy, informational service matching
(published only, availability, no eligibility/referral), audit, and regression.
"""
from fastapi.testclient import TestClient  # noqa: F401

from app.main import app  # noqa: F401
from app.db.session import SessionLocal
from app.models import AuditEvent, AssistanceRequest


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _service(client, seed, category="food", availability="unknown", publish=True, archive=False):
    r = client.post("/api/v1/services", headers=_auth(seed["tokens"]["admin1"]),
                    json={"name": f"Svc {category}", "category": category, "organization_id": seed["org1"], "availability": availability})
    sid = r.json()["id"]
    if publish:
        client.post(f"/api/v1/services/{sid}/publish", headers=_auth(seed["tokens"]["admin1"]))
    if archive:
        client.post(f"/api/v1/services/{sid}/archive", headers=_auth(seed["tokens"]["admin1"]))
    return sid


def _request(client, seed):
    sid = _service(client, seed, category="food")
    r = client.post("/api/v1/requests", headers=_auth(seed["tokens"]["ben1"]),
                    json={"service_id": sid, "need_description": "Need food support for my family."})
    rid = r.json()["id"]
    client.post(f"/api/v1/requests/{rid}/submit", headers=_auth(seed["tokens"]["ben1"]))
    return rid


def _household(client, seed):
    return client.get("/api/v1/households/me", headers=_auth(seed["tokens"]["ben1"])).json()["id"]


def _assessment(client, seed, token="cw1", **over):
    payload = {"organization_id": seed["org1"], "needs": [{"category": "food", "description": "Food need", "source": "beneficiary", "status": "reported"}]}
    payload.update(over)
    return client.post("/api/v1/assessments", headers=_auth(seed["tokens"][token]), json=payload)


# 1. Authorized assessment creation
def test_authorized_creation(client, seed):
    r = _assessment(client, seed)
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "draft"
    assert r.json()["revision"] == 1


# 2. Unauthorized creation rejected
def test_unauthorized_creation(client, seed):
    r = _assessment(client, seed, token="ben1")
    assert r.status_code == 403


# 3. Linked to correct household and request
def test_linked_to_household_and_request(client, seed):
    hid = _household(client, seed)
    rid = _request(client, seed)
    r = _assessment(client, seed, household_id=hid, request_id=rid)
    assert r.status_code == 201
    assert r.json()["household_id"] == hid
    assert r.json()["request_id"] == rid


# 4. Cross-organization access denied (admin)
def test_cross_org_access_denied(client, seed):
    aid = _assessment(client, seed).json()["id"]
    r = client.get(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["admin2"]))
    assert r.status_code == 404


# 5. Unauthorized caseworker access denied
def test_unauthorized_caseworker_access(client, seed):
    aid = _assessment(client, seed).json()["id"]
    r = client.get(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["cw2"]))
    assert r.status_code == 404


# 6. Draft update succeeds for authorized staff
def test_draft_update(client, seed):
    aid = _assessment(client, seed).json()["id"]
    r = client.put(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["cw1"]),
                   json={"information_sources": "Beneficiary interview", "missing_information": "Income proof"})
    assert r.status_code == 200
    assert r.json()["information_sources"] == "Beneficiary interview"


# 7. Unauthorized draft update rejected
def test_unauthorized_draft_update(client, seed):
    aid = _assessment(client, seed).json()["id"]
    r = client.put(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["cw2"]), json={"information_sources": "x"})
    assert r.status_code in (403, 404)


# 8. Invalid lifecycle transition rejected
def test_invalid_transition(client, seed):
    aid = _assessment(client, seed).json()["id"]
    # review while still draft is invalid
    r = client.post(f"/api/v1/assessments/{aid}/review", headers=_auth(seed["tokens"]["sup1"]),
                    json={"reviewer_comments": "x", "outcome": "completed"})
    assert r.status_code == 400


# 9. History and revisions preserved
def test_history_and_revisions(client, seed):
    aid = _assessment(client, seed).json()["id"]
    client.post(f"/api/v1/assessments/{aid}/submit", headers=_auth(seed["tokens"]["cw1"]))
    client.post(f"/api/v1/assessments/{aid}/review", headers=_auth(seed["tokens"]["sup1"]),
                json={"reviewer_comments": "done", "outcome": "completed"})
    rev = client.post(f"/api/v1/assessments/{aid}/revise", headers=_auth(seed["tokens"]["cw1"]))
    assert rev.status_code == 200
    new = rev.json()
    assert new["revision"] == 2
    assert new["revision_of_id"] == aid
    old = client.get(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["cw1"])).json()
    assert old["status"] == "superseded"
    assert any(h["new_status"] == "superseded" for h in old["history"])


# 10. Reported information distinguishable from verified
def test_reported_vs_verified(client, seed):
    payload = {"organization_id": seed["org1"], "needs": [
        {"category": "food", "source": "beneficiary", "status": "reported"},
        {"category": "shelter", "source": "verified", "status": "confirmed"},
    ]}
    aid = client.post("/api/v1/assessments", headers=_auth(seed["tokens"]["cw1"]), json=payload).json()["id"]
    needs = client.get(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["cw1"])).json()["needs"]
    by_cat = {n["category"]: n for n in needs}
    assert by_cat["food"]["source"] == "beneficiary" and by_cat["food"]["status"] == "reported"
    assert by_cat["shelter"]["source"] == "verified" and by_cat["shelter"]["status"] == "confirmed"


# 11. Unknown information not treated as negative
def test_unknown_not_negative(client, seed):
    payload = {"organization_id": seed["org1"], "needs": [{"category": "health", "source": "unknown", "status": "unknown"}]}
    r = client.post("/api/v1/assessments", headers=_auth(seed["tokens"]["cw1"]), json=payload)
    assert r.status_code == 201
    assert r.json()["needs"][0]["status"] == "unknown"


# 12. Missing information identified
def test_missing_information(client, seed):
    r = _assessment(client, seed, missing_information="No income documentation; address unverified")
    assert r.status_code == 201
    assert "income" in r.json()["missing_information"].lower()


# 13. Conflicting information presented neutrally (both retained)
def test_conflicting_info_neutral(client, seed):
    payload = {"organization_id": seed["org1"], "needs": [
        {"category": "food", "source": "beneficiary", "status": "reported", "description": "reports no food"},
        {"category": "food", "source": "verified", "status": "confirmed", "description": "staff observed food stock"},
    ]}
    aid = client.post("/api/v1/assessments", headers=_auth(seed["tokens"]["cw1"]), json=payload).json()["id"]
    needs = client.get(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["cw1"])).json()["needs"]
    food = [n for n in needs if n["category"] == "food"]
    assert len(food) == 2  # neither auto-resolved


# 14. Internal findings not exposed to beneficiaries
def test_internal_findings_hidden(client, seed):
    aid = _assessment(client, seed).json()["id"]
    r = client.get(f"/api/v1/assessments/{aid}", headers=_auth(seed["tokens"]["ben1"]))
    assert r.status_code == 404


# 15. Beneficiary-facing list follows visibility (empty)
def test_beneficiary_list_empty(client, seed):
    _assessment(client, seed)
    r = client.get("/api/v1/assessments", headers=_auth(seed["tokens"]["ben1"]))
    assert r.status_code == 200
    assert r.json() == []


# 16. Published relevant services appear as matches
def test_published_match(client, seed):
    _service(client, seed, category="food")
    aid = _assessment(client, seed).json()["id"]
    r = client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(seed["tokens"]["cw1"]))
    assert r.status_code == 200
    assert any(m["category"] == "food" for m in r.json())


# 17. Draft and archived services excluded
def test_draft_and_archived_excluded(client, seed):
    _service(client, seed, category="food", publish=False)          # draft
    _service(client, seed, category="food", publish=True, archive=True)  # archived
    aid = _assessment(client, seed).json()["id"]
    matches = client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(seed["tokens"]["cw1"])).json()
    assert matches == []


# 18. Unavailable services not presented as available
def test_unavailable_not_available(client, seed):
    _service(client, seed, category="food", availability="temporarily_unavailable")
    aid = _assessment(client, seed).json()["id"]
    matches = client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(seed["tokens"]["cw1"])).json()
    assert len(matches) == 1
    assert matches[0]["availability"] == "temporarily_unavailable"
    assert matches[0]["availability"] != "available"


# 19. Matching does not produce eligibility decisions
def test_match_no_eligibility(client, seed):
    _service(client, seed, category="food")
    aid = _assessment(client, seed).json()["id"]
    matches = client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(seed["tokens"]["cw1"])).json()
    for m in matches:
        assert "eligibility" not in m
        assert "score" not in m
        assert "priority" not in m


# 20. Matching does not create automatic referrals
def test_match_no_referral(client, seed):
    _service(client, seed, category="food")
    aid = _assessment(client, seed).json()["id"]
    db = SessionLocal()
    try:
        before = db.query(AssistanceRequest).count()
    finally:
        db.close()
    client.get(f"/api/v1/assessments/{aid}/service-matches", headers=_auth(seed["tokens"]["cw1"]))
    db = SessionLocal()
    try:
        after = db.query(AssistanceRequest).count()
    finally:
        db.close()
    assert after == before


# 21. Cross-organization data access restricted (list)
def test_cross_org_list_restricted(client, seed):
    _assessment(client, seed)
    r = client.get("/api/v1/assessments", headers=_auth(seed["tokens"]["admin2"]))
    assert r.status_code == 200
    assert r.json() == []


# 22. Assessment changes generate audit events
def test_audit_events(client, seed):
    aid = _assessment(client, seed).json()["id"]
    client.post(f"/api/v1/assessments/{aid}/submit", headers=_auth(seed["tokens"]["cw1"]))
    db = SessionLocal()
    try:
        events = db.query(AuditEvent).filter(AuditEvent.resource_type == "needs_assessment").all()
    finally:
        db.close()
    actions = {e.action for e in events}
    assert "assessment_created" in actions
    assert "assessment_submitted" in actions


# 23. Existing household functionality intact
def test_household_intact(client, seed):
    assert client.get("/api/v1/households/me", headers=_auth(seed["tokens"]["ben1"])).status_code == 200


# 24. Existing service catalogue intact
def test_service_catalogue_intact(client, seed):
    r = client.get("/api/v1/services", headers=_auth(seed["tokens"]["ben1"]))
    assert r.status_code == 200 and "items" in r.json()


# 25. Existing case-management functionality intact
def test_case_management_intact(client, seed):
    rid = _request(client, seed)
    a = client.put(f"/api/v1/requests/{rid}/assign", headers=_auth(seed["tokens"]["sup1"]), json={"assigned_worker_id": seed["cw1"]})
    assert a.status_code == 200
    tl = client.get(f"/api/v1/requests/{rid}/timeline", headers=_auth(seed["tokens"]["cw1"]))
    assert tl.status_code == 200


# 26. Existing beneficiary request submission intact
def test_request_submission_intact(client, seed):
    sid = _service(client, seed, category="food")
    r = client.post("/api/v1/requests", headers=_auth(seed["tokens"]["ben1"]),
                    json={"service_id": sid, "need_description": "Need assistance this month."})
    assert r.status_code == 201
    rid = r.json()["id"]
    s = client.post(f"/api/v1/requests/{rid}/submit", headers=_auth(seed["tokens"]["ben1"]))
    assert s.status_code == 200 and s.json()["status"] == "submitted"