import os
os.environ["DATABASE_URL"] = "sqlite:///./test_case_harness.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db.session import Base, get_db
from app.models import User, UserRole, Organization, Service, AssistanceRequest, RequestStatus
from app.core.security import get_password_hash

engine = create_engine("sqlite:///./test_case_harness.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name="Org", code="ORG", is_active=True)
    db.add(org); db.commit()
    cw = User(email="cw@t.com", full_name="CW", hashed_password=get_password_hash("Pass123!"), role=UserRole.CASE_WORKER, organization_id=org.id, is_active=True)
    db.add(cw); db.commit()
    svc = Service(organization_id=org.id, name="Svc", category="housing", status="published", is_active=True)
    db.add(svc); db.commit()
    req = AssistanceRequest(beneficiary_id=cw.id, service_id=svc.id, organization_id=org.id, status=RequestStatus.SUBMITTED, need_description="need", request_number="REQ-001", assigned_worker_id=cw.id)
    req2 = AssistanceRequest(beneficiary_id=cw.id, service_id=svc.id, organization_id=org.id, status=RequestStatus.SUBMITTED, need_description="need2", request_number="REQ-002", assigned_worker_id=None)
    db.add_all([req, req2]); db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)

def test_active_user_login_success():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    assert r.status_code == 200
    assert "access_token" in r.json()

def test_invalid_password_rejected():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "wrong"})
    assert r.status_code == 401

def test_authenticated_request_succeeds():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    r2 = client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code == 200

def test_unauthenticated_request_rejected():
    r = client.get("/api/v1/notifications")
    assert r.status_code == 401

def test_case_api_returns_existing_case():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    req = db.query(AssistanceRequest).filter(AssistanceRequest.assigned_worker_id.isnot(None)).first()
    rid = req.id
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code == 200
    assert r2.json()["id"] == rid

def test_case_api_nonexistent_case_rejected():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    r2 = client.get("/api/v1/requests/99999", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code == 404

def test_case_worker_can_access_assigned_case():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    req = db.query(AssistanceRequest).filter(AssistanceRequest.assigned_worker_id.isnot(None)).first()
    rid = req.id
    org_id = req.organization_id
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code == 200
    assert r2.json()["id"] == rid
    assert r2.json()["organization_id"] == org_id

def test_case_worker_cannot_access_unassigned_case():
    r = client.post("/api/v1/auth/login", json={"email": "cw@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    reqs = db.query(AssistanceRequest).filter(AssistanceRequest.assigned_worker_id.is_(None)).all()
    rid = reqs[0].id
    before = (reqs[0].status, reqs[0].need_description, reqs[0].organization_id)
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    print("EXACT_STATUS:", r2.status_code)
    db = TestingSessionLocal()
    reqs2 = db.query(AssistanceRequest).filter(AssistanceRequest.id == rid).all()
    after = (reqs2[0].status, reqs2[0].need_description, reqs2[0].organization_id)
    db.close()
    print("BEFORE:", before, "AFTER:", after)
    assert before == after
    assert r2.status_code in (403, 404)