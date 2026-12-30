"""MIZANIFY — Local Manual Test Environment seed & verify.

Creates an ISOLATED manual-test SQLite database (default: backend/manual_test.db)
with two synthetic organizations and 8 accounts, plus linked synthetic data.

SAFETY:
- Refuses to run against the operational database (backend/mizanify.db).
- Never touches, resets, or recreates the operational database.
- Idempotent: re-running without --reset does not duplicate data.
- Use --reset to rebuild the test database from scratch.

Usage (PowerShell):
  python seed_manual_test.py --reset     # (re)build test DB + seed
  python seed_manual_test.py             # seed if empty (idempotent)
  python seed_manual_test.py --verify    # verify logins + role/org isolation
"""
import argparse
import os
import sys

# --- Select the TEST database BEFORE importing the app (pydantic-settings reads env) ---
DEFAULT_TEST_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual_test.db")
TEST_DB_PATH = os.path.abspath(os.environ.get("MIZANIFY_MANUAL_DB", DEFAULT_TEST_DB))
OPERATIONAL_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mizanify.db")


def _guard_not_operational():
    if TEST_DB_PATH == os.path.abspath(OPERATIONAL_DB_PATH):
        raise SystemExit("REFUSED: target resolves to the operational database. Aborting.")
    if os.path.basename(TEST_DB_PATH).lower() == "mizanify.db":
        raise SystemExit("REFUSED: target filename is mizanify.db (operational). Aborting.")


_guard_not_operational()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["AI_ENABLED"] = "false"
os.environ["DEBUG"] = "true"

from app.db.session import Base, engine, SessionLocal  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.models import (  # noqa: E402
    User, UserRole, Organization, Household, FamilyMember, Service,
    AssistanceRequest, RequestStatus, RequestStatusHistory, CaseNote,
    CaseAssignmentHistory, AdditionalInfoRequest, NeedsAssessment, NeedRecord,
    AssessmentHistory, ServiceCategory,
)
from datetime import datetime  # noqa: E402

PASS_A = "Passw0rd!A"
PASS_B = "Passw0rd!B"

ACCOUNTS = [
    ("benA@example.com", "A Beneficiary", UserRole.BENEFICIARY, "ORGA", PASS_A),
    ("cwA@example.com", "A Caseworker", UserRole.CASE_WORKER, "ORGA", PASS_A),
    ("supA@example.com", "A Supervisor", UserRole.SUPERVISOR, "ORGA", PASS_A),
    ("adminA@example.com", "A Admin", UserRole.ORG_ADMIN, "ORGA", PASS_A),
    ("benB@example.com", "B Beneficiary", UserRole.BENEFICIARY, "ORGB", PASS_B),
    ("cwB@example.com", "B Caseworker", UserRole.CASE_WORKER, "ORGB", PASS_B),
    ("supB@example.com", "B Supervisor", UserRole.SUPERVISOR, "ORGB", PASS_B),
    ("adminB@example.com", "B Admin", UserRole.ORG_ADMIN, "ORGB", PASS_B),
]

CATEGORIES = [
    ("المساعدة الغذائية", "Food assistance"), ("المساعدة النقدية", "Cash assistance"),
    ("المأوى والإسكان", "Shelter and housing"), ("الدعم الصحي", "Health support"),
    ("التعليم", "Education"), ("الحماية", "Protection"),
    ("الدعم المتعلق بالإعاقة", "Disability-related support"),
    ("الخدمات الاجتماعية", "Social services"), ("المساعدة الطارئة", "Emergency assistance"),
    ("أخرى", "Other"),
]


def _mk_user(db, email, name, role, org_id, pw):
    return User(email=email, full_name=name, full_name_en=name, role=role,
                organization_id=org_id, is_active=True, is_verified=True,
                hashed_password=get_password_hash(pw))


def seed(reset=False):
    if reset and os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Organization).filter(Organization.code == "ORGA").first():
            print("Seed skipped: manual test data already present (use --reset to rebuild).")
            return
        # Categories
        for name, name_en in CATEGORIES:
            db.add(ServiceCategory(name=name, name_en=name_en, is_active=True))
        # Orgs
        orgA = Organization(name="Organization A (Synthetic)", code="ORGA", is_active=True)
        orgB = Organization(name="Organization B (Synthetic)", code="ORGB", is_active=True)
        db.add_all([orgA, orgB]); db.commit(); db.refresh(orgA); db.refresh(orgB)
        # Users
        users = {}
        for email, name, role, code, pw in ACCOUNTS:
            org = orgA if code == "ORGA" else orgB
            u = _mk_user(db, email, name, role, org.id, pw)
            db.add(u); users[email] = u
        db.commit()
        for u in users.values():
            db.refresh(u)
        benA, cwA, supA, adminA = (users["benA@example.com"], users["cwA@example.com"], users["supA@example.com"], users["adminA@example.com"])
        benB, cwB, supB, adminB = (users["benB@example.com"], users["cwB@example.com"], users["supB@example.com"], users["adminB@example.com"])

        # Households + members
        hhA = Household(household_reference="HH-A-001", primary_beneficiary_id=benA.id, organization_id=orgA.id,
                        contact_phone="0500000001", city="Riyadh", district="A-District", household_size=3,
                        housing_type="rented", housing_status="stable", information_status="confirmed", record_status="active")
        hhB = Household(household_reference="HH-B-001", primary_beneficiary_id=benB.id, organization_id=orgB.id,
                        contact_phone="0500000002", city="Jeddah", district="B-District", household_size=2,
                        housing_type="owned", housing_status="stable", information_status="confirmed", record_status="active")
        db.add_all([hhA, hhB]); db.commit(); db.refresh(hhA); db.refresh(hhB)
        db.add_all([
            FamilyMember(user_id=benA.id, household_id=hhA.id, full_name="A Child", family_relationship="child", has_disability=False, is_dependent=True, member_status="active"),
            FamilyMember(user_id=benA.id, household_id=hhA.id, full_name="A Spouse", family_relationship="spouse", has_disability=False, is_dependent=False, member_status="active"),
            FamilyMember(user_id=benB.id, household_id=hhB.id, full_name="B Child", family_relationship="child", has_disability=False, is_dependent=True, member_status="active"),
        ]); db.commit()

        # Services (published / draft / suspended)
        def svc(org, code, name, cat, status, avail, active):
            s = Service(organization_id=org.id, service_code=code, name=name, name_en=name, category=cat,
                        description=f"{name} description", department="Relief", coverage_area="National",
                        published_conditions="Synthetic conditions", contact_info="call 000",
                        status=status, availability=avail, is_active=active, requires_approval=True, created_by=adminA.id if org.id == orgA.id else adminB.id)
            db.add(s); db.commit(); db.refresh(s); return s
        sA_food = svc(orgA, "SVC-A-FOOD", "Food Basket A", "food", "published", "available", True)
        sA_cash = svc(orgA, "SVC-A-CASH", "Cash Aid A", "cash", "published", "limited", True)
        svc(orgA, "SVC-A-SHEL", "Shelter A", "shelter", "draft", "unknown", False)
        svc(orgA, "SVC-A-HEAL", "Health A", "health", "suspended", "temporarily_unavailable", False)
        sB_food = svc(orgB, "SVC-B-FOOD", "Food Basket B", "food", "published", "available", True)
        svc(orgB, "SVC-B-CASH", "Cash Aid B", "cash", "draft", "unknown", False)

        # Requests (varied statuses)
        def req(num, ben, service, org, status, assigned=None, desc="Synthetic need"):
            r = AssistanceRequest(request_number=num, beneficiary_id=ben.id, service_id=service.id,
                                  organization_id=org.id, assigned_worker_id=assigned.id if assigned else None,
                                  status=status, priority=0, need_description=desc,
                                  submitted_at=datetime.utcnow() if status != RequestStatus.DRAFT else None)
            db.add(r); db.commit(); db.refresh(r); return r
        rA1 = req("REQ-A-0001", benA, sA_food, orgA, RequestStatus.SUBMITTED)
        rA2 = req("REQ-A-0002", benA, sA_cash, orgA, RequestStatus.UNDER_VERIFICATION, assigned=cwA)
        rA3 = req("REQ-A-0003", benA, sA_food, orgA, RequestStatus.ADDITIONAL_INFO_REQUIRED, assigned=cwA)
        rA4 = req("REQ-A-0004", benA, sA_food, orgA, RequestStatus.CLOSED, assigned=cwA)
        rB1 = req("REQ-B-0001", benB, sB_food, orgB, RequestStatus.SUBMITTED)
        rB2 = req("REQ-B-0002", benB, sB_food, orgB, RequestStatus.UNDER_VERIFICATION, assigned=cwB)

        # Status history + assignment history + notes + additional info
        db.add_all([
            RequestStatusHistory(request_id=rA2.id, previous_status=None, new_status=RequestStatus.SUBMITTED, changed_by=benA.id, reason="created"),
            RequestStatusHistory(request_id=rA2.id, previous_status=RequestStatus.SUBMITTED, new_status=RequestStatus.UNDER_VERIFICATION, changed_by=cwA.id, reason="review"),
            CaseAssignmentHistory(request_id=rA2.id, assigned_worker_id=cwA.id, assigned_by=supA.id, reason="triage"),
            CaseNote(request_id=rA2.id, author_id=cwA.id, content="Internal synthetic note A", is_internal=True),
            AdditionalInfoRequest(request_id=rA3.id, requested_by=cwA.id, field_name="income", description="Provide income details", is_satisfied=False),
        ]); db.commit()

        # Assessments
        aA = NeedsAssessment(household_id=hhA.id, request_id=rA2.id, organization_id=orgA.id, author_id=cwA.id,
                             status="in_review", revision=1, information_sources="Beneficiary interview",
                             missing_information="Income proof")
        aB = NeedsAssessment(household_id=hhB.id, request_id=rB2.id, organization_id=orgB.id, author_id=cwB.id,
                             status="draft", revision=1, information_sources="Beneficiary interview")
        db.add_all([aA, aB]); db.commit(); db.refresh(aA); db.refresh(aB)
        db.add_all([
            NeedRecord(assessment_id=aA.id, category="food", source="beneficiary", status="reported", description="reports food need"),
            NeedRecord(assessment_id=aA.id, category="shelter", source="verified", status="confirmed", description="verified housing"),
            NeedRecord(assessment_id=aA.id, category="health", source="unknown", status="unknown"),
            AssessmentHistory(assessment_id=aA.id, previous_status=None, new_status="draft", changed_by=cwA.id, reason="created"),
            AssessmentHistory(assessment_id=aA.id, previous_status="draft", new_status="in_review", changed_by=cwA.id, reason="submitted"),
        ]); db.commit()
        print(f"Seed complete. Test DB: {TEST_DB_PATH}")
        print(f"Organizations: A={orgA.id} B={orgB.id}")
        for email, _, _, _, _ in ACCOUNTS:
            print(f"  {email}")
    finally:
        db.close()


def verify():
    from fastapi.testclient import TestClient
    from app.main import app
    ok = True
    with TestClient(app) as c:
        tokens = {}
        for email, _, _, _, pw in ACCOUNTS:
            r = c.post("/api/v1/auth/login", json={"email": email, "password": pw})
            status = "PASS" if r.status_code == 200 else "FAIL"
            if r.status_code != 200:
                ok = False
            print(f"[{status}] login {email} -> {r.status_code}")
            if r.status_code == 200:
                tokens[email] = r.json()["access_token"]

        def h(e):
            return {"Authorization": f"Bearer {tokens[e]}"}

        checks = [
            ("benA own household", c.get("/api/v1/households/me", headers=h("benA@example.com")).status_code == 200),
            ("benA own requests", c.get("/api/v1/requests", headers=h("benA@example.com")).status_code == 200),
            ("cwA queue", c.get("/api/v1/requests", headers=h("cwA@example.com")).status_code == 200),
            ("supA queue", c.get("/api/v1/requests", headers=h("supA@example.com")).status_code == 200),
            ("adminA services", c.get("/api/v1/services", headers=h("adminA@example.com")).status_code == 200),
            ("benB own household", c.get("/api/v1/households/me", headers=h("benB@example.com")).status_code == 200),
            ("cwB queue", c.get("/api/v1/requests", headers=h("cwB@example.com")).status_code == 200),
            ("supB queue", c.get("/api/v1/requests", headers=h("supB@example.com")).status_code == 200),
            ("adminB services", c.get("/api/v1/services", headers=h("adminB@example.com")).status_code == 200),
        ]
        # Cross-org isolation (find B request id via DB)
        db = SessionLocal()
        try:
            from app.models import AssistanceRequest
            b_req = db.query(AssistanceRequest).filter(AssistanceRequest.request_number == "REQ-B-0001").first()
            a_req = db.query(AssistanceRequest).filter(AssistanceRequest.request_number == "REQ-A-0001").first()
            a_hh = db.query(Household).filter(Household.household_reference == "HH-A-001").first()
            b_req_id, a_req_id, a_hh_id = b_req.id, a_req.id, a_hh.id
        finally:
            db.close()
        checks += [
            ("cross-org benA->B request denied", c.get(f"/api/v1/requests/{b_req_id}", headers=h("benA@example.com")).status_code in (403, 404)),
            ("cross-org benB->A household denied", c.get(f"/api/v1/households/{a_hh_id}", headers=h("benB@example.com")).status_code in (403, 404)),
            ("cross-org cwB->A case denied", c.get(f"/api/v1/requests/{a_req_id}", headers=h("cwB@example.com")).status_code in (403, 404)),
            ("benA cannot assign", c.put(f"/api/v1/requests/{a_req_id}/assign", headers=h("benA@example.com"), json={"assigned_worker_id": 1}).status_code == 403),
        ]
        for name, passed in checks:
            if not passed:
                ok = False
            print(f"[{'PASS' if passed else 'FAIL'}] {name}")
    print("VERIFY RESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    if args.verify:
        sys.exit(verify())
    seed(reset=args.reset)