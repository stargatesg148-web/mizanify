#!/usr/bin/env python
"""Create test data for permission and isolation testing"""

from datetime import datetime
from app.db.session import SessionLocal
from app.models import (
    User, UserRole, Organization, Service, BeneficiaryProfile, 
    FamilyMember, AssistanceRequest, CaseNote, AdditionalInfoRequest,
    RequestStatus
)
from app.services.auth_service import AuthService
from app.core.security import get_password_hash
from sqlalchemy.orm import Session

def create_test_data(db: Session):
    auth_service = AuthService(db)
    
    # Clean up existing test data (delete all users and organizations)
    from app.models import AssistanceRequest, CaseNote, AdditionalInfoRequest, FamilyMember, BeneficiaryProfile, Service
    db.query(AdditionalInfoRequest).delete()
    db.query(CaseNote).delete()
    db.query(AssistanceRequest).delete()
    db.query(FamilyMember).delete()
    db.query(BeneficiaryProfile).delete()
    db.query(Service).delete()
    db.query(User).delete()
    db.query(Organization).delete()
    db.commit()
    print("Cleaned up existing test data")
    
    # Create two organizations
    org1 = Organization(
        name="Ministry of Social Affairs - Riyadh",
        name_en="Ministry of Social Affairs - Riyadh",
        code="MSA-RIY",
        description="Main social affairs ministry branch in Riyadh",
        is_active=True
    )
    org2 = Organization(
        name="Ministry of Social Affairs - Jeddah",
        name_en="Ministry of Social Affairs - Jeddah",
        code="MSA-JED",
        description="Main social affairs ministry branch in Jeddah",
        is_active=True
    )
    db.add_all([org1, org2])
    db.commit()
    db.refresh(org1)
    db.refresh(org2)
    print(f"Created org1: {org1.name} (ID: {org1.id})")
    print(f"Created org2: {org2.name} (ID: {org2.id})")
    
    # Create users for org1
    admin1 = User(
        email="admin1@msa.gov.sa",
        full_name="Ahmed Al-Rashid",
        full_name_en="Ahmed Al-Rashid",
        role=UserRole.ORG_ADMIN,
        organization_id=org1.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Admin123!")
    )
    
    caseworker1 = User(
        email="caseworker1@msa.gov.sa",
        full_name="Fatima Al-Zahrani",
        full_name_en="Fatima Al-Zahrani",
        role=UserRole.CASE_WORKER,
        organization_id=org1.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Worker123!")
    )
    
    reviewer1 = User(
        email="reviewer1@msa.gov.sa",
        full_name="Mohammed Al-Shehri",
        full_name_en="Mohammed Al-Shehri",
        role=UserRole.SUPERVISOR,
        organization_id=org1.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Reviewer123!")
    )
    
    # Create users for org2
    admin2 = User(
        email="admin2@msa.gov.sa",
        full_name="Khalid Al-Mutairi",
        full_name_en="Khalid Al-Mutairi",
        role=UserRole.ORG_ADMIN,
        organization_id=org2.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Admin123!")
    )
    
    caseworker2 = User(
        email="caseworker2@msa.gov.sa",
        full_name="Noura Al-Ghamdi",
        full_name_en="Noura Al-Ghamdi",
        role=UserRole.CASE_WORKER,
        organization_id=org2.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Worker123!")
    )
    
    # System admin (no org)
    sysadmin = User(
        email="sysadmin@msa.gov.sa",
        full_name="System Administrator",
        full_name_en="System Administrator",
        role=UserRole.PLATFORM_ADMIN,
        organization_id=None,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("SysAdmin123!")
    )
    
    db.add_all([admin1, caseworker1, reviewer1, admin2, caseworker2, sysadmin])
    db.commit()
    for u in [admin1, caseworker1, reviewer1, admin2, caseworker2, sysadmin]:
        db.refresh(u)
        print(f"Created user: {u.email} ({u.role.value}) - Org: {u.organization_id}")
    
    # Create services for org1
    service1_1 = Service(
        name="Financial Assistance",
        name_en="Financial Assistance",
        description="Monthly financial aid for low-income families",
        description_en="Monthly financial aid for low-income families",
        category="financial",
        eligibility_criteria="Income below 3000 SAR/month",
        required_documents="National ID, Income Certificate, Family Book",
        organization_id=org1.id,
        is_active=True
    )
    service1_2 = Service(
        name="Medical Aid",
        name_en="Medical Aid",
        description="Medical treatment coverage for chronic diseases",
        description_en="Medical treatment coverage for chronic diseases",
        category="medical",
        eligibility_criteria="Chronic disease diagnosis",
        required_documents="Medical Report, National ID, Prescription",
        organization_id=org1.id,
        is_active=True
    )
    
    # Create services for org2
    service2_1 = Service(
        name="Housing Support",
        name_en="Housing Support",
        description="Rent assistance for homeless families",
        description_en="Rent assistance for homeless families",
        category="housing",
        eligibility_criteria="No owned property",
        required_documents="Lease Contract, National ID, Eviction Notice",
        organization_id=org2.id,
        is_active=True
    )
    
    db.add_all([service1_1, service1_2, service2_1])
    db.commit()
    for s in [service1_1, service1_2, service2_1]:
        db.refresh(s)
        print(f"Created service: {s.name} (Org: {s.organization_id})")
    
    # Create beneficiary users (linked to User table)
    ben_user1 = User(
        email="abdullah@example.com",
        full_name="Abdullah Al-Mansour",
        full_name_en="Abdullah Al-Mansour",
        phone="0501234567",
        national_id="1012345678",
        date_of_birth=datetime(1970, 1, 15),
        gender="male",
        role=UserRole.BENEFICIARY,
        organization_id=org1.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Beneficiary123!")
    )
    
    ben_user2 = User(
        email="aisha@example.com",
        full_name="Aisha Al-Qhtani",
        full_name_en="Aisha Al-Qhtani",
        phone="0502345678",
        national_id="1023456789",
        date_of_birth=datetime(1985, 5, 20),
        gender="female",
        role=UserRole.BENEFICIARY,
        organization_id=org1.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Beneficiary123!")
    )
    
    ben_user3 = User(
        email="saud@example.com",
        full_name="Saud Al-Harbi",
        full_name_en="Saud Al-Harbi",
        phone="0503456789",
        national_id="2012345678",
        date_of_birth=datetime(1965, 10, 10),
        gender="male",
        role=UserRole.BENEFICIARY,
        organization_id=org2.id,
        is_active=True,
        is_verified=True,
        hashed_password=get_password_hash("Beneficiary123!")
    )
    
    db.add_all([ben_user1, ben_user2, ben_user3])
    db.commit()
    for u in [ben_user1, ben_user2, ben_user3]:
        db.refresh(u)
        print(f"Created beneficiary user: {u.email} (ID: {u.id})")
    
    # Create beneficiary profiles
    ben1 = BeneficiaryProfile(
        user_id=ben_user1.id,
        address="Al-Malaz, Riyadh",
        city="Riyadh",
        district="Al-Malaz",
        postal_code="12831",
        household_size=4,
        monthly_income=2500,
        income_source="unemployed",
        housing_type="rented",
        has_disability=False,
        consent_given=True,
        consent_date=datetime(2026, 1, 15)
    )
    
    ben2 = BeneficiaryProfile(
        user_id=ben_user2.id,
        address="Al-Naseem, Riyadh",
        city="Riyadh",
        district="Al-Naseem",
        postal_code="14231",
        household_size=2,
        monthly_income=1800,
        income_source="part_time",
        housing_type="rented",
        has_disability=False,
        consent_given=True,
        consent_date=datetime(2026, 1, 20)
    )
    
    ben3 = BeneficiaryProfile(
        user_id=ben_user3.id,
        address="Al-Balad, Jeddah",
        city="Jeddah",
        district="Al-Balad",
        postal_code="22231",
        household_size=1,
        monthly_income=3000,
        income_source="retired",
        housing_type="owned",
        has_disability=False,
        consent_given=True,
        consent_date=datetime(2026, 1, 10)
    )
    
    db.add_all([ben1, ben2, ben3])
    db.commit()
    for b in [ben1, ben2, ben3]:
        db.refresh(b)
        print(f"Created beneficiary profile for user: {b.user_id}")
    
    # Create family members (linked to beneficiary users)
    fm1 = FamilyMember(
        user_id=ben_user1.id,
        full_name="Sara Al-Mansour",
        full_name_en="Sara Al-Mansour",
        family_relationship="spouse",
        date_of_birth=datetime(1975, 3, 22),
        gender="female",
        national_id="1012345679",
        has_disability=False,
        is_dependent=True
    )
    fm2 = FamilyMember(
        user_id=ben_user1.id,
        full_name="Omar Al-Mansour",
        full_name_en="Omar Al-Mansour",
        family_relationship="child",
        date_of_birth=datetime(2005, 7, 15),
        gender="male",
        national_id="1012345680",
        has_disability=False,
        is_dependent=True
    )
    fm3 = FamilyMember(
        user_id=ben_user1.id,
        full_name="Layla Al-Mansour",
        full_name_en="Layla Al-Mansour",
        family_relationship="child",
        date_of_birth=datetime(2010, 11, 30),
        gender="female",
        national_id="1012345681",
        has_disability=False,
        is_dependent=True
    )
    
    fm4 = FamilyMember(
        user_id=ben_user2.id,
        full_name="Yusuf Al-Qhtani",
        full_name_en="Yusuf Al-Qhtani",
        family_relationship="child",
        date_of_birth=datetime(2015, 2, 14),
        gender="male",
        national_id="1023456790",
        has_disability=False,
        is_dependent=True
    )
    
    db.add_all([fm1, fm2, fm3, fm4])
    db.commit()
    for fm in [fm1, fm2, fm3, fm4]:
        db.refresh(fm)
        print(f"Created family member: {fm.full_name} for user {fm.user_id}")
    
    # Create assistance requests
    req1 = AssistanceRequest(
        beneficiary_id=ben_user1.id,
        service_id=service1_1.id,
        request_number="REQ-2026-000001",
        need_description="Request for monthly financial aid due to unemployment",
        need_description_en="Request for monthly financial aid due to unemployment",
        status=RequestStatus.SUBMITTED,
        priority=3,
        assigned_worker_id=None,
        organization_id=org1.id
    )
    
    req2 = AssistanceRequest(
        beneficiary_id=ben_user2.id,
        service_id=service1_2.id,
        request_number="REQ-2026-000002",
        need_description="Request for coverage of chronic disease medication",
        need_description_en="Request for coverage of chronic disease medication",
        status=RequestStatus.UNDER_HUMAN_REVIEW,
        priority=5,
        assigned_worker_id=caseworker1.id,
        organization_id=org1.id
    )
    
    req3 = AssistanceRequest(
        beneficiary_id=ben_user3.id,
        service_id=service2_1.id,
        request_number="REQ-2026-000003",
        need_description="Request for rent assistance after eviction notice",
        need_description_en="Request for rent assistance after eviction notice",
        status=RequestStatus.SUBMITTED,
        priority=3,
        assigned_worker_id=None,
        organization_id=org2.id
    )
    
    db.add_all([req1, req2, req3])
    db.commit()
    for r in [req1, req2, req3]:
        db.refresh(r)
        print(f"Created request: {r.request_number} (Status: {r.status.value}, Org: {r.organization_id})")
    
    # Create case notes
    cn1 = CaseNote(
        request_id=req2.id,
        author_id=caseworker1.id,
        content="Initial assessment completed. Applicant qualifies for medical aid.",
        is_internal=True
    )
    
    cn2 = CaseNote(
        request_id=req1.id,
        author_id=caseworker1.id,
        content="Document verification in progress. Missing income certificate.",
        is_internal=True
    )
    
    db.add_all([cn1, cn2])
    db.commit()
    for cn in [cn1, cn2]:
        db.refresh(cn)
        print(f"Created case note for request {cn.request_id}")
    
    # Create additional info requests
    air1 = AdditionalInfoRequest(
        request_id=req1.id,
        requested_by=caseworker1.id,
        field_name="income_certificate",
        description="Please provide updated income certificate from employer",
        description_en="Please provide updated income certificate from employer",
        is_satisfied=False,
        responded_at=None
    )
    
    db.add(air1)
    db.commit()
    db.refresh(air1)
    print(f"Created additional info request for request {air1.request_id}")
    
    print("\n=== TEST DATA CREATED SUCCESSFULLY ===")
    print(f"Organizations: 2")
    print(f"Users: 9 (1 Platform Admin, 2 Org Admins, 2 Case Workers, 1 Supervisor, 3 Beneficiaries)")
    print(f"Services: 3 (2 in org1, 1 in org2)")
    print(f"Beneficiary Profiles: 3 (2 in org1, 1 in org2)")
    print(f"Family Members: 4")
    print(f"Assistance Requests: 3 (2 in org1, 1 in org2)")
    print(f"Case Notes: 2")
    print(f"Additional Info Requests: 1")
    print("\n=== TEST ACCOUNTS ===")
    print("Platform Admin: sysadmin@msa.gov.sa / SysAdmin123!")
    print("Org1 Admin: admin1@msa.gov.sa / Admin123!")
    print("Org1 Case Worker: caseworker1@msa.gov.sa / Worker123!")
    print("Org1 Supervisor: reviewer1@msa.gov.sa / Reviewer123!")
    print("Org2 Admin: admin2@msa.gov.sa / Admin123!")
    print("Org2 Case Worker: caseworker2@msa.gov.sa / Worker123!")
    print("Beneficiary 1: abdullah@example.com / Beneficiary123!")
    print("Beneficiary 2: aisha@example.com / Beneficiary123!")
    print("Beneficiary 3: saud@example.com / Beneficiary123!")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        create_test_data(db)
    finally:
        db.close()