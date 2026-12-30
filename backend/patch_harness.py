p = 'test_case_api_harness.py'
s = open(p).read()
old = '    req = AssistanceRequest(beneficiary_id=cw.id, service_id=svc.id, organization_id=org.id, status=RequestStatus.SUBMITTED, need_description="need", request_number="REQ-001", assigned_worker_id=cw.id)\n    db.add(req); db.commit()'
new = '    req = AssistanceRequest(beneficiary_id=cw.id, service_id=svc.id, organization_id=org.id, status=RequestStatus.SUBMITTED, need_description="need", request_number="REQ-001", assigned_worker_id=cw.id)\n    req2 = AssistanceRequest(beneficiary_id=cw.id, service_id=svc.id, organization_id=org.id, status=RequestStatus.SUBMITTED, need_description="need2", request_number="REQ-002", assigned_worker_id=None)\n    db.add_all([req, req2]); db.commit()'
assert old in s, "old not found"
s = s.replace(old, new)
test = '''

def test_case_worker_cannot_access_unassigned_case():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    reqs = db.query(AssistanceRequest).filter(AssistanceRequest.assigned_worker_id.is_(None)).all()
    rid = reqs[0].id
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code in (403, 404)
'''
s = s + test
open(p, 'w').write(s)
print("done")
"