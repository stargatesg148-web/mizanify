import os
os.environ["DATABASE_URL"] = "sqlite:///./test_supervisor.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db.session import Base, get_db
from app.models import User, UserRole, Organization, Service, AssistanceRequest, RequestStatus
from app.core.security import get_password_hash

engine = create_engine("sqlite:///./test_supervisor.db", connect_args={"check_same_thread": False})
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
    org = Organization(name="OrgA", code="ORGA", is_active=True)
    db.add(org); db.commit()
    sup = User(email="sup@t.com", full_name="Sup", hashed_password=get_password_hash("Pass123!"), role=UserRole.SUPERVISOR, organization_id=org.id, is_active=True)
    cw = User(email="cw@t.com", full_name="CW", hashed_password=get_password_hash("Pass123!"), role=UserRole.CASE_WORKER, organization_id=org.id, is_active=True)
    db.add_all([sup, cw]); db.commit()
    svc = Service(organization_id=org.id, name="Svc", category="housing", status="published", is_active=True)
    db.add(svc); db.commit()
    req = AssistanceRequest(beneficiary_id=cw.id, service_id=svc.id, organization_id=org.id, status=RequestStatus.SUBMITTED, need_description="need", request_number="REQ-001", assigned_worker_id=cw.id)
    db.add(req); db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)

def test_supervisor_can_access_own_org_case():
    r = client.post("/api/v1/auth/login", json={"email": "sup@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    req = db.query(AssistanceRequest).first()
    rid = req.id
    org_id = req.organization_id
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code == 200
    assert r2.json()["id"] == rid
    assert r2.json()["organization_id"] == org_id