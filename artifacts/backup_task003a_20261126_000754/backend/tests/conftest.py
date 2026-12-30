"""Pytest fixtures for MIZANIFY household tests.

Uses an isolated temporary SQLite database so the operational database is never
touched. Environment variables are set BEFORE importing the application so that
pydantic-settings picks them up.
"""
import os
import tempfile
import atexit

# Isolated temp database for the test session
_DB_FD, _DB_PATH = tempfile.mkstemp(suffix="_households_test.db")
os.close(_DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{_DB_PATH}"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["AI_ENABLED"] = "false"
os.environ["DEBUG"] = "true"

import pytest
from fastapi.testclient import TestClient

from app.db.session import Base, engine, SessionLocal
from app.core.security import get_password_hash
from app.models import User, UserRole, Organization, ServiceCategory
from app.main import app


DEFAULT_CATEGORIES = [
    ("المساعدة الغذائية", "Food assistance"),
    ("المساعدة النقدية", "Cash assistance"),
    ("المأوى والإسكان", "Shelter and housing"),
    ("الدعم الصحي", "Health support"),
    ("التعليم", "Education"),
    ("الحماية", "Protection"),
    ("الدعم المتعلق بالإعاقة", "Disability-related support"),
    ("الخدمات الاجتماعية", "Social services"),
    ("المساعدة الطارئة", "Emergency assistance"),
    ("أخرى", "Other"),
]


def _seed_categories(db):
    if db.query(ServiceCategory).count() == 0:
        for name, name_en in DEFAULT_CATEGORIES:
            db.add(ServiceCategory(name=name, name_en=name_en, is_active=True))
        db.commit()


def _cleanup_db():
    try:
        os.remove(_DB_PATH)
    except OSError:
        pass


atexit.register(_cleanup_db)


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _seed_categories(db)
    finally:
        db.close()
    with TestClient(app) as c:
        yield c


def _mk_user(db, email, full_name, role, org_id, password="Passw0rd!"):
    user = User(
        email=email,
        full_name=full_name,
        full_name_en=full_name,
        role=role,
        organization_id=org_id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash(password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client, email, password="Passw0rd!"):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def seed(client):
    db = SessionLocal()
    try:
        org1 = Organization(name="Org One", code="ORG1", is_active=True)
        org2 = Organization(name="Org Two", code="ORG2", is_active=True)
        db.add_all([org1, org2])
        db.commit()
        db.refresh(org1)
        db.refresh(org2)

        ben1 = _mk_user(db, "ben1@example.com", "Beneficiary One", UserRole.BENEFICIARY, org1.id)
        ben2 = _mk_user(db, "ben2@example.com", "Beneficiary Two", UserRole.BENEFICIARY, org1.id)
        ben3 = _mk_user(db, "ben3@example.com", "Beneficiary Three", UserRole.BENEFICIARY, org2.id)
        cw1 = _mk_user(db, "cw1@example.com", "Caseworker One", UserRole.CASE_WORKER, org1.id)
        cw2 = _mk_user(db, "cw2@example.com", "Caseworker Two", UserRole.CASE_WORKER, org2.id)
        admin1 = _mk_user(db, "admin1@example.com", "Admin One", UserRole.ORG_ADMIN, org1.id)
        admin2 = _mk_user(db, "admin2@example.com", "Admin Two", UserRole.ORG_ADMIN, org2.id)
        sup1 = _mk_user(db, "sup1@example.com", "Supervisor One", UserRole.SUPERVISOR, org1.id)
        platform = _mk_user(db, "platform@example.com", "Platform Admin", UserRole.PLATFORM_ADMIN, None)

        tokens = {
            "ben1": _login(client, "ben1@example.com"),
            "ben2": _login(client, "ben2@example.com"),
            "ben3": _login(client, "ben3@example.com"),
            "cw1": _login(client, "cw1@example.com"),
            "cw2": _login(client, "cw2@example.com"),
            "admin1": _login(client, "admin1@example.com"),
            "admin2": _login(client, "admin2@example.com"),
            "sup1": _login(client, "sup1@example.com"),
            "platform": _login(client, "platform@example.com"),
        }
        return {
            "org1": org1.id,
            "org2": org2.id,
            "ben1": ben1.id,
            "ben2": ben2.id,
            "ben3": ben3.id,
            "cw1": cw1.id,
            "cw2": cw2.id,
            "admin1": admin1.id,
            "admin2": admin2.id,
            "sup1": sup1.id,
            "platform": platform.id,
            "tokens": tokens,
        }
    finally:
        db.close()