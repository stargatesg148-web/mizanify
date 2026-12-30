import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.security import get_password_hash, verify_password

def test_password_hash_roundtrip():
    h = get_password_hash("secret123")
    assert verify_password("secret123", h) is True
    assert verify_password("wrong", h) is False

def test_user_model():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db.session import Base
    from app.models import User, UserRole, Organization
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    org = Organization(name="Org", code="ORG", is_active=True)
    db.add(org); db.commit()
    u = User(email="a@b.com", full_name="A", hashed_password=get_password_hash("x"), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(u); db.commit()
    assert db.query(User).count() == 1
    db.close()
