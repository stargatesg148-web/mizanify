import os
os.environ["DATABASE_URL"] = "sqlite:///./test_sup_rev.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db.session import Base, get_db
from app.models import User, UserRole, Organization, Service, AssistanceRequest, RequestStatus
from app.core.security import get_password_hash

engine = create_engine("sqlite:///./test_sup_rev.db", connect_args={"check_same_thread": False})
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
    supb = User(email="supb@t.com", full_name="SupB", hashed_password=get_password_hash("Pass123!"), role=UserRole.SUPERVISOR, organization_id=orgb.id, is_active=True)
    cwa = User(email="cwa@t.com", full_name="CWA", hashed_password=get_password_hash("Pass123!"), role=UserRole.CASE_WORKER, organization_id=orga.id, is_active=True)
    db.add_all([supb, cwa]); db.commit()
    svca = Service(organization_id=orga.id, name="SvcA", category="housing", status="published", is_active=True)
    db.add(svca); db.commit()
    reqa = AssistanceRequest(beneficiary_id=cwa.id, service_id=svca.id, organization_id=orga.id, status=RequestStatus.SUBMITTED, need_description="need", request_number="REQ-A1", assigned_worker_id=cwa.id)
    db.add(reqa); db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)

def test_supervisor_b_cannot_access_org_a_case():
    r = client.post("/api/v1/auth/login", json={"email": "supb@t.com", "password": "Pass123!"})
    tok = r.json()["access_token"]
    db = TestingSessionLocal()
    from app.models import AssistanceRequest
    req = db.query(AssistanceRequest).first()
    rid = req.id
    db.close()
    r2 = client.get(f"/api/v1/requests/{rid}", headers={"Authorization": f"Bearer {tok}"})
    assert r2.status_code in (403, 404)