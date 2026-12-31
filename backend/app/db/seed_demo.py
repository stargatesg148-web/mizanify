import os
from app.db.session import SessionLocal
from app.models import Organization, User, UserRole
from app.core.security import get_password_hash

DEMO_USERS = [
    ("admin@mizanify.demo", "Demo Admin", UserRole.ORG_ADMIN),
    ("caseworker@mizanify.demo", "Demo Case Worker", UserRole.CASE_WORKER),
    ("beneficiary@mizanify.demo", "Demo Beneficiary", UserRole.BENEFICIARY),
]

def seed_demo_users():
    if os.environ.get("SEED_DEMO_USERS") != "1":
        return
    db = SessionLocal()
    try:
        org = db.query(Organization).filter_by(code="DEMO").first()
        if not org:
            org = Organization(name="Mizanify Demo Organization", code="DEMO", is_active=True)
            db.add(org)
            db.commit()
            db.refresh(org)
        for email, name, role in DEMO_USERS:
            if not db.query(User).filter_by(email=email).first():
                db.add(User(
                    email=email,
                    hashed_password=get_password_hash("Demo@2027"),
                    full_name=name,
                    role=role,
                    organization_id=org.id,
                    is_active=True,
                    is_verified=True,
                ))
        db.commit()
    finally:
        db.close()