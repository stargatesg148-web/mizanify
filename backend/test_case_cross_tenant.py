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
    orga = Organization(name="OrgA", code="ORGA", is_active=True)
    orgb = Organization(name="OrgB", code="ORGB", is_active=True)
    db.add_all([orga, orgb]); db.commit()
    cwa = User(email="cwa@t.com", full_name="CWA", hashed_password=get_password_hash("Pass123!"), role=UserRole.CASE_WORKER, organization_id=orga.id, is_active=True)
    cwb = User(email="cwb@t.com", full_name="CWB", hashed_password=get_password_hash("Pass123!"), role=UserRole.CASE_WORKER, organization_id=orgb.id, is_active=True)
    db.add_all([cwa, cwb]); db.commit()
    svca = Service(organization_id=orga.id, name="SvcA", category="housing", status="published", is_active=True)
    svcb = Service(organization_id=orgb.id, name="SvcB", category="housing", status="published", is_active=True)
    db.add_all([svca, svcb]); db.commit()
    reqb = AssistanceRequest(beneficiary_id=cwb.id, service_id=svcb.id, organization_id=orgb.id, status=RequestStatus.SUBMITTED, need_description="need", request_number="REQ-B1", assigned_worker_id=cwb.id)
    db.add(reqb); db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)

def test_cross_tenant_case_access_denied():
    r = client.post("/api/v1/auth/login", json={"email": "cwa@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    req = db.query(AssistanceRequest).first()
    rid = req.id
    before = (req.status, req.need_description, req.organization_id)
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    print("EXACT_STATUS:", r2.status_code)
    print("RESPONSE:", r2.text[:200])
    db = TestingSessionLocal()
    req2 = db.query(AssistanceRequest).filter(AssistanceRequest.id == rid).first()
    after = (req2.status, req2.need_description, req2.organization_id)
    db.close()
    print("BEFORE:", before, "AFTER:", after)
    assert before == after
    assert r2.status_code in (403, 404)