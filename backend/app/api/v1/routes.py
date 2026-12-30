from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db.session import get_db
from app.core.dependencies import get_current_user, get_current_active_user, require_roles, require_org_access
from app.schemas import (
    UserLogin, Token, UserCreate, UserUpdate, UserChangePassword, UserResponse,
    OrganizationCreate, OrganizationUpdate, OrganizationResponse,
    BeneficiaryProfileCreate, BeneficiaryProfileUpdate, BeneficiaryProfileResponse,
    FamilyMemberCreate, FamilyMemberUpdate, FamilyMemberResponse,
    HouseholdCreate, HouseholdUpdate, HouseholdResponse,
    ServiceCreate, ServiceUpdate, ServiceResponse,
    ServiceRequirementCreate, ServiceRequirementUpdate, ServiceRequirementResponse,
    ServiceCategoryCreate, ServiceCategoryResponse,
    NeedsAssessmentCreate, NeedsAssessmentUpdate, NeedsAssessmentResponse,
    ReviewerFindings, AssessmentHistoryResponse, ServiceMatchResponse,
    AssistanceRequestCreate, AssistanceRequestUpdate, AssistanceRequestStatusUpdate,
    AssistanceRequestAssign, AssistanceRequestResponse, AssistanceRequestDetail,
    CaseNoteCreate, CaseNoteUpdate, CaseNoteResponse,
    AdditionalInfoRequestCreate, AdditionalInfoRequestSubmit, AdditionalInfoRequestResponse,
    NotificationResponse, HealthResponse, AIAnalysisRequest, AIAnalysisResponse,
    PaginatedResponse,
    ConversationCreate, ConversationResponse, ConversationMessageCreate, ConversationMessageResponse
)
from app.services.auth_service import AuthService, UserService, OrganizationService
from app.services.request_service import AssistanceRequestService
from app.services.assessment_service import AssessmentService
from app.services.ai_service import ai_service
from app.models import User, UserRole, RequestStatus, Service, Household, FamilyMember, ServiceRequirement, ServiceCategory, Organization, Conversation, ConversationMessage
from app.data.emergency_services import get_services

router = APIRouter()


# Health check
@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"
    return HealthResponse(
        status="ok",
        version="1.0.0",
        database=db_status,
        ai_enabled=settings.AI_ENABLED,
        ai_available=ai_service.is_available()
    )


# Authentication
@router.post("/auth/login", response_model=Token)
def login(credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    auth_service = AuthService(db)
    user = auth_service.authenticate_user(credentials.email, credentials.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    tokens = auth_service.create_tokens(user)
    
    # Log audit
    from app.models import AuditEvent
    audit = AuditEvent(
        user_id=user.id,
        action="login",
        resource_type="auth",
        details=f"User logged in from {request.client.host}",
        success=True
    )
    db.add(audit)
    db.commit()
    
    return tokens


@router.post("/auth/refresh", response_model=Token)
def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    auth_service = AuthService(db)
    tokens = auth_service.refresh_tokens(refresh_token)
    if not tokens:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    return tokens


@router.post("/auth/logout")
def logout(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    from app.models import AuditEvent
    audit = AuditEvent(
        user_id=current_user.id,
        action="logout",
        resource_type="auth",
        details="User logged out",
        success=True
    )
    db.add(audit)
    db.commit()
    return {"message": "Logged out successfully"}


@router.get("/auth/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_active_user)):
    return current_user


@router.put("/auth/me", response_model=UserResponse)
def update_current_user(user_data: UserUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    user_service = UserService(db)
    updated = user_service.update_user(current_user.id, user_data, current_user)
    return updated


@router.put("/auth/me/password")
def change_password(password_data: UserChangePassword, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    auth_service = AuthService(db)
    if not auth_service.change_password(current_user, password_data.current_password, password_data.new_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    return {"message": "Password changed successfully"}


# Users (Admin only)
@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(user_data: UserCreate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    user_service = UserService(db)
    if current_user.role == UserRole.ORG_ADMIN:
        user_data.organization_id = current_user.organization_id
    try:
        user = user_service.create_user(user_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return user


@router.get("/users", response_model=PaginatedResponse)
def list_users(
    page: int = 1,
    page_size: int = 20,
    role: Optional[UserRole] = None,
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
    current_user: User = Depends(require_roles(UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)),
    db: Session = Depends(get_db)
):
    user_service = UserService(db)
    org_id = current_user.organization_id if current_user.role in (UserRole.SUPERVISOR, UserRole.ORG_ADMIN) else None
    users, total = user_service.list_users(organization_id=org_id, role=role, is_active=is_active, search=search, page=page, page_size=page_size)
    return PaginatedResponse(
        items=[UserResponse.model_validate(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


@router.get("/users/{user_id}", response_model=UserResponse)
def get_user(user_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    user_service = UserService(db)
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role == UserRole.ORG_ADMIN and user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    return user


@router.put("/users/{user_id}", response_model=UserResponse)
def update_user(user_id: int, user_data: UserUpdate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    user_service = UserService(db)
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role == UserRole.ORG_ADMIN and user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    updated = user_service.update_user(user_id, user_data, current_user)
    return updated


@router.delete("/users/{user_id}")
def deactivate_user(user_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    user_service = UserService(db)
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if current_user.role == UserRole.ORG_ADMIN and user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    user_service.deactivate_user(user_id, current_user)
    return {"message": "User deactivated"}


# Organizations
@router.post("/organizations", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(org_data: OrganizationCreate, current_user: User = Depends(require_roles(UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    org_service = OrganizationService(db)
    try:
        org = org_service.create_organization(org_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return org


@router.get("/organizations", response_model=PaginatedResponse)
def list_organizations(
    page: int = 1,
    page_size: int = 20,
    is_active: Optional[bool] = None,
    current_user: User = Depends(require_roles(UserRole.PLATFORM_ADMIN)),
    db: Session = Depends(get_db)
):
    org_service = OrganizationService(db)
    orgs, total = org_service.list_organizations(is_active=is_active, page=page, page_size=page_size)
    return PaginatedResponse(
        items=[OrganizationResponse.model_validate(org) for org in orgs],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


@router.get("/organizations/{org_id}", response_model=OrganizationResponse)
def get_organization(org_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    org_service = OrganizationService(db)
    org = org_service.get_organization(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    if current_user.role == UserRole.ORG_ADMIN and org.id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    return org


@router.put("/organizations/{org_id}", response_model=OrganizationResponse)
def update_organization(org_id: int, org_data: OrganizationUpdate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    org_service = OrganizationService(db)
    org = org_service.get_organization(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    if current_user.role == UserRole.ORG_ADMIN and org.id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized")
    updated = org_service.update_organization(org_id, org_data, current_user)
    return updated


# Beneficiary Profile
@router.get("/beneficiary/profile", response_model=BeneficiaryProfileResponse)
def get_beneficiary_profile(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries have profiles")
    if not current_user.beneficiary_profile:
        from app.models import BeneficiaryProfile
        profile = BeneficiaryProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return current_user.beneficiary_profile


@router.put("/beneficiary/profile", response_model=BeneficiaryProfileResponse)
def update_beneficiary_profile(profile_data: BeneficiaryProfileUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries have profiles")
    if not current_user.beneficiary_profile:
        from app.models import BeneficiaryProfile
        profile = BeneficiaryProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(current_user)
    
    update_data = profile_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_user.beneficiary_profile, field, value)
    if profile_data.consent_given and not current_user.beneficiary_profile.consent_given:
        current_user.beneficiary_profile.consent_date = datetime.utcnow()
    current_user.beneficiary_profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user.beneficiary_profile)
    return current_user.beneficiary_profile


# Family Members
def _own_household_ids(db: Session, user: User):
    return [h.id for h in db.query(Household).filter(Household.primary_beneficiary_id == user.id).all()]


def _find_own_family_member(db: Session, user: User, member_id: int):
    """POP-003: a beneficiary's family = persons linked to their own account
    OR members of a household they head (persons need no User account)."""
    from app.models import FamilyMember
    member = db.query(FamilyMember).filter(FamilyMember.id == member_id).first()
    if member is None:
        return None
    if member.user_id == user.id:
        return member
    if member.household_id is not None and member.household_id in _own_household_ids(db, user):
        return member
    from app.models import HouseholdMembershipHistory
    rows = db.query(HouseholdMembershipHistory).filter(
        HouseholdMembershipHistory.family_member_id == member_id,
        HouseholdMembershipHistory.effective_to.is_(None)).all()
    own_ids = set(_own_household_ids(db, user))
    if any(r.household_id in own_ids for r in rows):
        return member
    return None


def _ensure_no_duplicate_member(db: Session, org_id, full_name, date_of_birth, gender,
                                national_id, household_id, exclude_id=None):
    """POP-004: legacy member create/update must enforce the same
    PopulationService duplicate-person identity rules as the POP APIs
    (national_id, linked account, or normalized name + exact DOB;
    unknown-DOB same-household name+gender). Violations are HTTP 409.
    exclude_id is the member being updated (self-exclusion)."""
    from app.services.population_service import PopulationService
    try:
        PopulationService(db).ensure_no_duplicate_person(
            org_id, full_name, date_of_birth=date_of_birth, gender=gender,
            national_id=national_id, linked_user_id=None,
            exclude_id=exclude_id, household_id=household_id)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


def _get_or_create_my_household(db: Session, user: User):
    household = db.query(Household).filter(Household.primary_beneficiary_id == user.id).first()
    if household is None:
        household = Household(
            household_reference=_generate_household_reference_for_user(db),
            primary_beneficiary_id=user.id,
            organization_id=user.organization_id,
        )
        db.add(household)
        db.flush()
    return household


def _generate_household_reference_for_user(db: Session) -> str:
    year = datetime.utcnow().year
    count = db.query(Household).count() + 1
    return f"HH-{year}-{count:06d}"


@router.get("/beneficiary/family", response_model=List[FamilyMemberResponse])
def list_family_members(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries can manage family members")
    from app.models import FamilyMember
    own_ids = _own_household_ids(db, current_user)
    q = db.query(FamilyMember).filter(FamilyMember.user_id == current_user.id)
    if own_ids:
        q = db.query(FamilyMember).filter(
            (FamilyMember.user_id == current_user.id) | (FamilyMember.household_id.in_(own_ids)))
    return q.order_by(FamilyMember.id.asc()).all()


@router.post("/beneficiary/family", response_model=FamilyMemberResponse, status_code=status.HTTP_201_CREATED)
def create_family_member(member_data: FamilyMemberCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries can manage family members")
    from app.models import FamilyMember, HouseholdMembershipHistory
    from sqlalchemy.exc import IntegrityError
    household = _get_or_create_my_household(db, current_user)
    org_id = current_user.organization_id or household.organization_id
    if org_id is None:
        raise HTTPException(status_code=400, detail="Beneficiary has no organization")
    # POP-003: relatives registered by a beneficiary have no login account of
    # their own; user_id stays NULL (membership in the headed household is
    # what makes them this beneficiary's family).
    # POP-004: enforce PopulationService duplicate-person identity rules.
    _ensure_no_duplicate_member(
        db, org_id, member_data.full_name, member_data.date_of_birth,
        member_data.gender, member_data.national_id, household.id)
    member = FamilyMember(
        user_id=None,
        organization_id=org_id,
        household_id=household.id,
        **member_data.model_dump(),
    )
    db.add(member)
    try:
        db.flush()
        db.add(HouseholdMembershipHistory(
            organization_id=org_id, household_id=household.id, family_member_id=member.id,
            effective_from=datetime.utcnow(), effective_to=None, reason="joined",
            source="legacy_route", recorded_by=current_user.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="duplicate national_id in organization")
    db.refresh(member)
    return member


@router.put("/beneficiary/family/{member_id}", response_model=FamilyMemberResponse)
def update_family_member(member_id: int, member_data: FamilyMemberUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries can manage family members")
    member = _find_own_family_member(db, current_user, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Family member not found")
    update_data = member_data.model_dump(exclude_unset=True)
    # POP-004: merged identity must not duplicate another person in the org.
    org_id = member.organization_id or current_user.organization_id
    if org_id is not None:
        _ensure_no_duplicate_member(
            db, org_id,
            update_data.get("full_name", member.full_name),
            update_data.get("date_of_birth", member.date_of_birth),
            update_data.get("gender", member.gender),
            update_data.get("national_id", member.national_id),
            member.household_id, exclude_id=member.id)
    for field, value in update_data.items():
        setattr(member, field, value)
    member.updated_at = datetime.utcnow()
    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="duplicate national_id in organization")
    db.refresh(member)
    return member


@router.delete("/beneficiary/family/{member_id}")
def delete_family_member(member_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries can manage family members")
    member = _find_own_family_member(db, current_user, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Family member not found")
    # Soft deactivate: preserve historical records; close open membership.
    member.member_status = "inactive"
    member.updated_at = datetime.utcnow()
    from app.models import HouseholdMembershipHistory
    now = datetime.utcnow()
    for row in db.query(HouseholdMembershipHistory).filter(
            HouseholdMembershipHistory.family_member_id == member.id,
            HouseholdMembershipHistory.effective_to.is_(None)).all():
        if row.effective_from < now:
            row.effective_to = now
    db.commit()
    return {"message": "Family member deactivated"}


# Households
def _generate_household_reference(db: Session) -> str:
    year = datetime.utcnow().year
    count = db.query(Household).count() + 1
    return f"HH-{year}-{count:06d}"


def _get_household_or_404(db: Session, household_id: int) -> Household:
    household = db.query(Household).filter(Household.id == household_id).first()
    if not household:
        raise HTTPException(status_code=404, detail="Household not found")
    return household


def _authorize_household_view(household: Household, current_user: User) -> None:
    if current_user.role == UserRole.PLATFORM_ADMIN:
        return
    if current_user.role == UserRole.BENEFICIARY:
        if household.primary_beneficiary_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized")
        return
    # Case worker / supervisor / org admin: same organization only
    if household.organization_id is None or current_user.organization_id != household.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized")


def _authorize_household_edit(household: Household, current_user: User) -> None:
    if current_user.role == UserRole.PLATFORM_ADMIN:
        return
    if current_user.role == UserRole.BENEFICIARY:
        if household.primary_beneficiary_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized")
        return
    if current_user.role == UserRole.ORG_ADMIN:
        if household.organization_id is None or current_user.organization_id != household.organization_id:
            raise HTTPException(status_code=403, detail="Not authorized")
        return
    raise HTTPException(status_code=403, detail="Insufficient permissions")


def _household_response(db: Session, household: Household) -> HouseholdResponse:
    return HouseholdResponse.model_validate(household)


@router.get("/households/me", response_model=HouseholdResponse)
def get_my_household(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries have a household profile")
    household = db.query(Household).filter(Household.primary_beneficiary_id == current_user.id).first()
    if not household:
        household = Household(
            household_reference=_generate_household_reference(db),
            primary_beneficiary_id=current_user.id,
            organization_id=current_user.organization_id,
        )
        db.add(household)
        db.flush()
        # Link the beneficiary's own account-linked person record (if any)
        # that is not yet attached to a household (POP-003 semantics).
        from app.models import HouseholdMembershipHistory
        orphans = db.query(FamilyMember).filter(
            FamilyMember.user_id == current_user.id,
            FamilyMember.household_id.is_(None),
        ).all()
        for orphan in orphans:
            orphan.household_id = household.id
            if orphan.organization_id is None:
                orphan.organization_id = current_user.organization_id
            if orphan.organization_id is not None:
                db.add(HouseholdMembershipHistory(
                    organization_id=orphan.organization_id, household_id=household.id,
                    family_member_id=orphan.id, effective_from=datetime.utcnow(),
                    effective_to=None, reason="joined", source="legacy_route",
                    recorded_by=current_user.id))
        db.commit()
        db.refresh(household)
    return _household_response(db, household)


@router.get("/households/{household_id}", response_model=HouseholdResponse)
def get_household(household_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    household = _get_household_or_404(db, household_id)
    _authorize_household_view(household, current_user)
    return _household_response(db, household)


@router.put("/households/{household_id}", response_model=HouseholdResponse)
def update_household(household_id: int, household_data: HouseholdUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    household = _get_household_or_404(db, household_id)
    _authorize_household_edit(household, current_user)
    update_data = household_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(household, field, value)
    household.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(household)
    return _household_response(db, household)


@router.get("/households/{household_id}/members", response_model=List[FamilyMemberResponse])
def list_household_members(
    household_id: int,
    include_inactive: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    household = _get_household_or_404(db, household_id)
    _authorize_household_view(household, current_user)
    query = db.query(FamilyMember).filter(FamilyMember.household_id == household_id)
    if not include_inactive:
        query = query.filter(FamilyMember.member_status == "active")
    return query.order_by(FamilyMember.created_at.asc()).all()


@router.post("/households/{household_id}/members", response_model=FamilyMemberResponse, status_code=status.HTTP_201_CREATED)
def create_household_member(household_id: int, member_data: FamilyMemberCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    household = _get_household_or_404(db, household_id)
    _authorize_household_edit(household, current_user)
    from app.models import HouseholdMembershipHistory
    from sqlalchemy.exc import IntegrityError
    org_id = household.organization_id or current_user.organization_id
    if org_id is None:
        raise HTTPException(status_code=400, detail="Household has no organization")
    # POP-003: household members are persons in their own right; they do not
    # inherit the head's login account as their user_id.
    # POP-004: enforce PopulationService duplicate-person identity rules.
    _ensure_no_duplicate_member(
        db, org_id, member_data.full_name, member_data.date_of_birth,
        member_data.gender, member_data.national_id, household_id)
    member = FamilyMember(
        user_id=None,
        organization_id=org_id,
        household_id=household_id,
        **member_data.model_dump(),
    )
    db.add(member)
    try:
        db.flush()
        db.add(HouseholdMembershipHistory(
            organization_id=org_id, household_id=household_id, family_member_id=member.id,
            effective_from=datetime.utcnow(), effective_to=None, reason="joined",
            source="legacy_route", recorded_by=current_user.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="duplicate national_id in organization")
    db.refresh(member)
    return member


@router.put("/households/{household_id}/members/{member_id}", response_model=FamilyMemberResponse)
def update_household_member(member_id: int, member_data: FamilyMemberUpdate, household_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    household = _get_household_or_404(db, household_id)
    _authorize_household_edit(household, current_user)
    member = db.query(FamilyMember).filter(FamilyMember.id == member_id, FamilyMember.household_id == household_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Family member not found")
    update_data = member_data.model_dump(exclude_unset=True)
    # POP-004: merged identity must not duplicate another person in the org.
    org_id = member.organization_id or household.organization_id or current_user.organization_id
    if org_id is not None:
        _ensure_no_duplicate_member(
            db, org_id,
            update_data.get("full_name", member.full_name),
            update_data.get("date_of_birth", member.date_of_birth),
            update_data.get("gender", member.gender),
            update_data.get("national_id", member.national_id),
            household_id, exclude_id=member.id)
    for field, value in update_data.items():
        setattr(member, field, value)
    member.updated_at = datetime.utcnow()
    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="duplicate national_id in organization")
    db.refresh(member)
    return member


@router.delete("/households/{household_id}/members/{member_id}")
def deactivate_household_member(member_id: int, household_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    household = _get_household_or_404(db, household_id)
    _authorize_household_edit(household, current_user)
    member = db.query(FamilyMember).filter(FamilyMember.id == member_id, FamilyMember.household_id == household_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Family member not found")
    # Soft deactivate: preserve historical record; close open membership.
    member.member_status = "inactive"
    member.updated_at = datetime.utcnow()
    from app.models import HouseholdMembershipHistory
    now = datetime.utcnow()
    for row in db.query(HouseholdMembershipHistory).filter(
            HouseholdMembershipHistory.family_member_id == member.id,
            HouseholdMembershipHistory.effective_to.is_(None)).all():
        if row.effective_from < now:
            row.effective_to = now
    db.commit()
    return {"message": "Family member deactivated"}


# Services
def _log_audit(db: Session, user: User, action: str, resource_type: str, resource_id: Optional[int], details: Optional[str] = None):
    from app.models import AuditEvent
    db.add(AuditEvent(
        user_id=user.id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        success=True,
    ))


def _service_or_404(db: Session, service_id: int) -> Service:
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    return service


def _can_manage_service(service: Service, user: User) -> bool:
    if user.role == UserRole.PLATFORM_ADMIN:
        return True
    if user.role == UserRole.ORG_ADMIN:
        return service.organization_id == user.organization_id
    return False


def _can_view_service(service: Service, user: User) -> bool:
    if user.role == UserRole.PLATFORM_ADMIN:
        return True
    if user.role == UserRole.BENEFICIARY:
        return (
            service.organization_id == user.organization_id
            and service.status == "published"
            and service.is_active
        )
    # case_worker / supervisor / org_admin: own organization only
    return service.organization_id == user.organization_id


def _generate_service_code(db: Session, organization_id: int) -> str:
    year = datetime.utcnow().year
    seq = db.query(Service).filter(Service.organization_id == organization_id).count() + 1
    while True:
        code = f"SVC-{year}-{seq:04d}"
        exists = db.query(Service).filter(Service.service_code == code).first()
        if not exists:
            return code
        seq += 1


@router.post("/services", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(service_data: ServiceCreate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    if current_user.role == UserRole.ORG_ADMIN and service_data.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Cannot create services for other organizations")
    org = db.query(Organization).filter(Organization.id == service_data.organization_id).first()
    if not org:
        raise HTTPException(status_code=400, detail="Organization not found")
    data = service_data.model_dump()
    if data.get("service_code"):
        if db.query(Service).filter(Service.service_code == data["service_code"]).first():
            raise HTTPException(status_code=400, detail="Service code already exists")
    else:
        data["service_code"] = _generate_service_code(db, service_data.organization_id)
    service = Service(
        **data,
        status="draft",
        is_active=False,
        created_by=current_user.id,
    )
    db.add(service)
    _log_audit(db, current_user, "create_service", "service", None, f"Created service {service.name}")
    db.commit()
    db.refresh(service)
    return service


@router.get("/services", response_model=PaginatedResponse)
def list_services(
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    availability: Optional[str] = None,
    organization_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    query = db.query(Service)
    if current_user.role == UserRole.BENEFICIARY:
        query = query.filter(
            Service.organization_id == current_user.organization_id,
            Service.status == "published",
            Service.is_active == True,
        )
    elif current_user.role in [UserRole.CASE_WORKER, UserRole.SUPERVISOR, UserRole.ORG_ADMIN]:
        query = query.filter(Service.organization_id == current_user.organization_id)
    if organization_id and current_user.role == UserRole.PLATFORM_ADMIN:
        query = query.filter(Service.organization_id == organization_id)
    if search:
        like = f"%{search}%"
        query = query.filter(
            Service.name.ilike(like)
            | Service.name_en.ilike(like)
            | Service.description.ilike(like)
            | Service.service_code.ilike(like)
        )
    if category:
        query = query.filter(Service.category == category)
    if status is not None and current_user.role != UserRole.BENEFICIARY:
        query = query.filter(Service.status == status)
    if availability:
        query = query.filter(Service.availability == availability)
    if is_active is not None:
        query = query.filter(Service.is_active == is_active)
    total = query.count()
    services = query.order_by(Service.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[ServiceResponse.model_validate(s) for s in services],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size if page_size else 0,
    )


@router.get("/services/{service_id}", response_model=ServiceResponse)
def get_service(service_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_view_service(service, current_user):
        raise HTTPException(status_code=404, detail="Service not found")
    return service


def _apply_service_update(service: Service, update_data: dict):
    for field, value in update_data.items():
        setattr(service, field, value)
    service.updated_at = datetime.utcnow()


@router.put("/services/{service_id}", response_model=ServiceResponse)
def update_service(service_id: int, service_data: ServiceUpdate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    update_data = service_data.model_dump(exclude_unset=True)
    if update_data.get("service_code") and update_data["service_code"] != service.service_code:
        if db.query(Service).filter(Service.service_code == update_data["service_code"], Service.id != service_id).first():
            raise HTTPException(status_code=400, detail="Service code already exists")
    _apply_service_update(service, update_data)
    _log_audit(db, current_user, "update_service", "service", service.id, f"Updated service {service.name}")
    db.commit()
    db.refresh(service)
    return service


@router.patch("/services/{service_id}", response_model=ServiceResponse)
def patch_service(service_id: int, service_data: ServiceUpdate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    update_data = service_data.model_dump(exclude_unset=True)
    previous_availability = service.availability
    if update_data.get("service_code") and update_data["service_code"] != service.service_code:
        if db.query(Service).filter(Service.service_code == update_data["service_code"], Service.id != service_id).first():
            raise HTTPException(status_code=400, detail="Service code already exists")
    _apply_service_update(service, update_data)
    _log_audit(db, current_user, "update_service", "service", service.id, f"Updated service {service.name}")
    if "availability" in update_data and update_data["availability"] != previous_availability:
        _log_audit(db, current_user, "service_availability_changed", "service", service.id,
                   f"Availability {previous_availability} -> {update_data['availability']}")
    db.commit()
    db.refresh(service)
    return service


@router.post("/services/{service_id}/publish", response_model=ServiceResponse)
def publish_service(service_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    if service.status not in ("draft", "suspended"):
        raise HTTPException(status_code=400, detail=f"Cannot publish from status {service.status}")
    if not service.name or not service.category:
        raise HTTPException(status_code=400, detail="Service requires a name and category before publishing")
    if not service.organization_id:
        raise HTTPException(status_code=400, detail="Service requires a valid organization")
    service.status = "published"
    service.is_active = True
    service.updated_at = datetime.utcnow()
    _log_audit(db, current_user, "publish_service", "service", service.id, f"Published service {service.name}")
    db.commit()
    db.refresh(service)
    return service


@router.post("/services/{service_id}/suspend", response_model=ServiceResponse)
def suspend_service(service_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    if service.status != "published":
        raise HTTPException(status_code=400, detail=f"Cannot suspend from status {service.status}")
    service.status = "suspended"
    service.is_active = False
    service.updated_at = datetime.utcnow()
    _log_audit(db, current_user, "suspend_service", "service", service.id, f"Suspended service {service.name}")
    db.commit()
    db.refresh(service)
    return service


@router.post("/services/{service_id}/archive", response_model=ServiceResponse)
def archive_service(service_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    if service.status not in ("draft", "published", "suspended"):
        raise HTTPException(status_code=400, detail=f"Cannot archive from status {service.status}")
    service.status = "archived"
    service.is_active = False
    service.updated_at = datetime.utcnow()
    _log_audit(db, current_user, "archive_service", "service", service.id, f"Archived service {service.name}")
    db.commit()
    db.refresh(service)
    return service


@router.get("/services/{service_id}/requirements", response_model=List[ServiceRequirementResponse])
def list_service_requirements(service_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_view_service(service, current_user):
        raise HTTPException(status_code=404, detail="Service not found")
    query = db.query(ServiceRequirement).filter(ServiceRequirement.service_id == service_id)
    if current_user.role == UserRole.BENEFICIARY:
        query = query.filter(ServiceRequirement.is_active == True)
    return query.order_by(ServiceRequirement.display_order.asc()).all()


@router.post("/services/{service_id}/requirements", response_model=ServiceRequirementResponse, status_code=status.HTTP_201_CREATED)
def create_service_requirement(service_id: int, req_data: ServiceRequirementCreate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    req = ServiceRequirement(service_id=service_id, **req_data.model_dump())
    db.add(req)
    _log_audit(db, current_user, "create_service_requirement", "service", service_id, f"Added requirement {req.title}")
    db.commit()
    db.refresh(req)
    return req


@router.put("/services/{service_id}/requirements/{req_id}", response_model=ServiceRequirementResponse)
def update_service_requirement(req_id: int, req_data: ServiceRequirementUpdate, service_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    req = db.query(ServiceRequirement).filter(ServiceRequirement.id == req_id, ServiceRequirement.service_id == service_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Requirement not found")
    for field, value in req_data.model_dump(exclude_unset=True).items():
        setattr(req, field, value)
    req.updated_at = datetime.utcnow()
    _log_audit(db, current_user, "update_service_requirement", "service", service_id, f"Updated requirement {req.title}")
    db.commit()
    db.refresh(req)
    return req


@router.delete("/services/{service_id}/requirements/{req_id}")
def deactivate_service_requirement(req_id: int, service_id: int, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = _service_or_404(db, service_id)
    if not _can_manage_service(service, current_user):
        raise HTTPException(status_code=403, detail="Not authorized")
    req = db.query(ServiceRequirement).filter(ServiceRequirement.id == req_id, ServiceRequirement.service_id == service_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Requirement not found")
    req.is_active = False
    req.updated_at = datetime.utcnow()
    _log_audit(db, current_user, "deactivate_service_requirement", "service", service_id, f"Deactivated requirement {req.title}")
    db.commit()
    return {"message": "Requirement deactivated"}


# Service categories (configurable)
@router.get("/service-categories", response_model=List[ServiceCategoryResponse])
def list_service_categories(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    return db.query(ServiceCategory).order_by(ServiceCategory.name.asc()).all()


@router.post("/service-categories", response_model=ServiceCategoryResponse, status_code=status.HTTP_201_CREATED)
def create_service_category(cat_data: ServiceCategoryCreate, current_user: User = Depends(require_roles(UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    if db.query(ServiceCategory).filter(ServiceCategory.name == cat_data.name).first():
        raise HTTPException(status_code=400, detail="Category already exists")
    cat = ServiceCategory(**cat_data.model_dump())
    db.add(cat)
    _log_audit(db, current_user, "create_service_category", "service_category", None, f"Created category {cat.name}")
    db.commit()
    db.refresh(cat)
    return cat


# Beneficiaries (for org staff)
@router.get("/beneficiaries", response_model=PaginatedResponse)
def list_beneficiaries(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(require_roles(UserRole.CASE_WORKER, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)),
    db: Session = Depends(get_db)
):
    from app.models import BeneficiaryProfile, User
    query = db.query(BeneficiaryProfile).join(User, BeneficiaryProfile.user_id == User.id)
    if current_user.role != UserRole.PLATFORM_ADMIN:
        query = query.filter(User.organization_id == current_user.organization_id)
    total = query.count()
    beneficiaries = query.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[BeneficiaryProfileResponse.model_validate(b) for b in beneficiaries],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


# Assistance Requests
@router.post("/requests", response_model=AssistanceRequestResponse, status_code=status.HTTP_201_CREATED)
def create_request(request_data: AssistanceRequestCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Only beneficiaries can create requests")
    request_service = AssistanceRequestService(db)
    try:
        request = request_service.create_request(request_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return request


@router.get("/requests", response_model=PaginatedResponse)
def list_requests(
    page: int = 1,
    page_size: int = 20,
    status: Optional[RequestStatus] = None,
    priority: Optional[int] = None,
    assigned_to_me: bool = False,
    unassigned: bool = False,
    assigned_worker_id: Optional[int] = None,
    search: Optional[str] = None,
    service_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    request_service = AssistanceRequestService(db)
    requests, total = request_service.list_requests(
        current_user,
        status=status,
        priority=priority,
        assigned_to_me=assigned_to_me,
        unassigned=unassigned,
        assigned_worker_id=assigned_worker_id,
        search=search,
        service_id=service_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[AssistanceRequestResponse.model_validate(req) for req in requests],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


@router.get("/requests/{request_id}", response_model=AssistanceRequestDetail)
def get_request(request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    request = request_service.get_request(request_id, current_user)
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    detail = AssistanceRequestDetail.model_validate(request)
    if current_user.role == UserRole.BENEFICIARY:
        # Never expose internal notes or assignment history to beneficiaries
        detail.case_notes = [n for n in request.case_notes if not n.is_internal]
        detail.assignment_history = []
    return detail


@router.put("/requests/{request_id}", response_model=AssistanceRequestResponse)
def update_request(request_id: int, request_data: AssistanceRequestUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    request = request_service.update_request(request_id, request_data, current_user)
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return request


@router.post("/requests/{request_id}/submit", response_model=AssistanceRequestResponse)
def submit_request(request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    request = request_service.submit_request(request_id, current_user)
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return request


@router.put("/requests/{request_id}/status", response_model=AssistanceRequestResponse)
def update_request_status(request_id: int, status_update: AssistanceRequestStatusUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    try:
        request = request_service.update_status(request_id, status_update, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return request


@router.put("/requests/{request_id}/assign", response_model=AssistanceRequestResponse)
def assign_request(request_id: int, assign_data: AssistanceRequestAssign, current_user: User = Depends(require_roles(UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    try:
        request = request_service.assign_worker(request_id, assign_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return request


# Case Notes
@router.post("/requests/{request_id}/notes", response_model=CaseNoteResponse, status_code=status.HTTP_201_CREATED)
def add_case_note(request_id: int, note_data: CaseNoteCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    try:
        note = request_service.add_case_note(request_id, note_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    if not note:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return note


@router.put("/requests/{request_id}/notes/{note_id}", response_model=CaseNoteResponse)
def edit_case_note(note_id: int, note_data: CaseNoteUpdate, request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    try:
        note = request_service.edit_case_note(note_id, note_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found or access denied")
    return note


@router.get("/requests/{request_id}/notes", response_model=List[CaseNoteResponse])
def list_case_notes(request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    request = request_service.get_request(request_id, current_user)
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    # Filter internal notes for beneficiaries
    if current_user.role == UserRole.BENEFICIARY:
        return [n for n in request.case_notes if not n.is_internal]
    return request.case_notes


@router.get("/requests/{request_id}/timeline")
def get_request_timeline(request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    events = request_service.get_case_timeline(request_id, current_user)
    if events is None:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return events


# Additional Info Requests
@router.post("/requests/{request_id}/additional-info", response_model=AdditionalInfoRequestResponse, status_code=status.HTTP_201_CREATED)
def request_additional_info(request_id: int, info_data: AdditionalInfoRequestCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    try:
        info_req = request_service.request_additional_info(request_id, info_data, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not info_req:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    return info_req


@router.put("/additional-info/{info_id}/respond", response_model=AdditionalInfoRequestResponse)
def respond_additional_info(info_id: int, submit_data: AdditionalInfoRequestSubmit, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    request_service = AssistanceRequestService(db)
    info_req = request_service.submit_additional_info(info_id, submit_data, current_user)
    if not info_req:
        raise HTTPException(status_code=404, detail="Additional info request not found or access denied")
    return info_req


# Needs Assessments (staff-only; informational, human review)
@router.post("/assessments", response_model=NeedsAssessmentResponse, status_code=status.HTTP_201_CREATED)
def create_assessment(data: NeedsAssessmentCreate, current_user: User = Depends(require_roles(UserRole.CASE_WORKER, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    try:
        a = service.create(data, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return a


@router.get("/assessments", response_model=List[NeedsAssessmentResponse])
def list_assessments(household_id: Optional[int] = None, request_id: Optional[int] = None, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    return service.list(current_user, household_id=household_id, request_id=request_id)


@router.get("/assessments/{assessment_id}", response_model=NeedsAssessmentResponse)
def get_assessment(assessment_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    a = service.get(assessment_id, current_user)
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return a


@router.put("/assessments/{assessment_id}", response_model=NeedsAssessmentResponse)
def update_assessment(assessment_id: int, data: NeedsAssessmentUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    try:
        a = service.update(assessment_id, data, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return a


@router.post("/assessments/{assessment_id}/submit", response_model=NeedsAssessmentResponse)
def submit_assessment(assessment_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    try:
        a = service.submit(assessment_id, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return a


@router.post("/assessments/{assessment_id}/review", response_model=NeedsAssessmentResponse)
def review_assessment(assessment_id: int, findings: ReviewerFindings, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    try:
        a = service.review(assessment_id, findings, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return a


@router.post("/assessments/{assessment_id}/revise", response_model=NeedsAssessmentResponse)
def revise_assessment(assessment_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    try:
        a = service.revise(assessment_id, current_user)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return a


@router.get("/assessments/{assessment_id}/history", response_model=List[AssessmentHistoryResponse])
def assessment_history(assessment_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    a = service.get(assessment_id, current_user)
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return a.history


@router.get("/assessments/{assessment_id}/service-matches", response_model=List[ServiceMatchResponse])
def assessment_service_matches(assessment_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    service = AssessmentService(db)
    matches = service.service_matches(assessment_id, current_user)
    if matches is None:
        raise HTTPException(status_code=404, detail="Assessment not found or access denied")
    return matches


# Notifications
@router.get("/notifications", response_model=List[NotificationResponse])
def list_notifications(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    from app.models import Notification
    return db.query(Notification).filter(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(50).all()


@router.put("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    from app.models import Notification
    notification = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == current_user.id).first()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.commit()
    return {"message": "Notification marked as read"}


# AI Analysis
@router.get("/ai/status")
def ai_status():
    return ai_service.get_status()


@router.post("/ai/analyze", response_model=AIAnalysisResponse)
def analyze_request(analysis_request: AIAnalysisRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if current_user.role == UserRole.BENEFICIARY:
        raise HTTPException(status_code=403, detail="Beneficiaries cannot trigger AI analysis")
    
    request_service = AssistanceRequestService(db)
    request = request_service.get_request(analysis_request.request_id, current_user)
    if not request:
        raise HTTPException(status_code=404, detail="Request not found or access denied")
    
    # Prepare data for analysis
    beneficiary = request.beneficiary
    profile = beneficiary.beneficiary_profile
    service = request.service
    
    request_data = {
        "request_number": request.request_number,
        "service_name": service.name,
        "need_description": request.need_description,
        "additional_info": request.additional_info,
        "household_size": profile.household_size if profile else 1,
        "monthly_income": profile.monthly_income if profile else None,
        "housing_type": profile.housing_type if profile else None,
        "has_disability": profile.has_disability if profile else False,
        "medical_conditions": profile.medical_conditions if profile else None,
        "special_circumstances": profile.special_circumstances if profile else None,
    }
    
    result = ai_service.analyze_request(request_data)
    
    # Store AI results on request
    request.ai_summary = result.summary
    request.ai_priority = result.proposed_priority
    request.ai_uncertainty = result.uncertainty_level
    request.ai_flags = str(result.needs_human_review)
    db.commit()
    
    return AIAnalysisResponse(**result.to_dict())


# Import settings
from app.core.config import settings


@router.post("/agent/conversations", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    data: ConversationCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    conv = Conversation(user_id=current_user.id, organization_id=current_user.organization_id, title=data.title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.get("/agent/conversations", response_model=List[ConversationResponse])
def list_conversations(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    convs = db.query(Conversation).filter(Conversation.user_id == current_user.id).order_by(Conversation.updated_at.desc()).all()
    return convs


@router.get("/agent/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/agent/conversations/{conversation_id}/messages", response_model=List[ConversationMessageResponse])
def list_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = db.query(ConversationMessage).filter(ConversationMessage.conversation_id == conversation_id).order_by(ConversationMessage.created_at.asc()).all()
    return msgs


@router.post("/agent/conversations/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
def add_message(
    conversation_id: int,
    data: ConversationMessageCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msg = ConversationMessage(conversation_id=conversation_id, role=data.role, content=data.content, metadata_json=data.metadata_json)
    db.add(msg)
    conv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(msg)
    ai_status = "not_applicable"
    emergency_services = None
    emergency_prompt = None
    emergency_keywords = ["emergency", "طوار", "طار", "urgent", "فورا", "help", "مساعدة", "hospital", "مستشفى", "ambulance", "إسعاف", "اسعاف"]
    is_arabic = any('\u0600' <= c <= '\u06FF' for c in (data.content or ""))
    country_map = {"لبنان": "LB", "lebanon": "LB", "الإمارات": "AE", "uae": "AE", "emirates": "AE", "السعودية": "SA", "saudi": "SA", "saudi arabia": "SA"}
    detected_country = None
    for k, v in country_map.items():
        if k in (data.content or "").lower():
            detected_country = v
            break
    # Check if previous messages in this conversation contained emergency intent
    prev_emergency = False
    if data.role == "user":
        prev_msgs = db.query(ConversationMessage).filter(ConversationMessage.conversation_id == conversation_id).all()
        prev_emergency = any(any(kw in (m.content or "").lower() for kw in emergency_keywords) for m in prev_msgs if m.id != msg.id)
    is_emergency = data.role == "user" and (any(k in (data.content or "").lower() for k in emergency_keywords) or (prev_emergency and detected_country is not None))
    if is_emergency:
        if detected_country and not any(k in (data.content or "").lower() for k in emergency_keywords):
            # Location context provided after emergency
            emergency_services = get_services(detected_country) if False else None
            if is_arabic:
                emergency_prompt = "تم حفظ موقعك. يرجى إدخال المدينة أو المنطقة للحصول على أرقام الطوارئ."
            else:
                emergency_prompt = "Location saved. Please provide your city or region for emergency numbers."
        else:
            if is_arabic:
                emergency_prompt = "يرجى تقديم بلدك ومدينتك الحالية للحصول على أرقام الطوارئ الموثوقة."
            else:
                emergency_prompt = "Please provide your current country and city to get verified local emergency numbers."
        ai_status = "EMERGENCY_CLARIFICATION"
        return {"message": msg, "ai_status": ai_status, "emergency_services": emergency_services, "emergency_prompt": emergency_prompt}
    if data.role == "user":
        if not settings.AI_ENABLED:
            ai_status = "AI_UNAVAILABLE"
        elif settings.AI_PROVIDER == "gemini":
            if not settings.GEMINI_API_KEY:
                ai_status = "AI_NOT_CONFIGURED"
            else:
                try:
                    from google import genai
                    client = genai.Client(api_key=settings.GEMINI_API_KEY, http_options={"retry_options": {"attempts": 1}, "timeout": 30000})
                    resp = client.models.generate_content(model=settings.GEMINI_MODEL, contents=data.content)
                    reply_text = resp.text if hasattr(resp, "text") else str(resp)
                    reply_msg = ConversationMessage(conversation_id=conversation_id, role="assistant", content=reply_text)
                    db.add(reply_msg)
                    conv.updated_at = datetime.utcnow()
                    db.commit()
                    db.refresh(reply_msg)
                    ai_status = "AI_RESPONSE_GENERATED"
                except Exception as e:
                    db.rollback()
                    ai_status = "AI_PROVIDER_ERROR"
                    import logging
                    diag_logger = logging.getLogger("provider_diagnostics")
                    status_code = getattr(e, "status_code", None)
                    err_type = type(e).__name__
                    oai_err = getattr(e, "body", None) or getattr(e, "error", None)
                    req_id = getattr(e, "request_id", None)
                    diag_logger.error("provider=gemini error: type=%s status=%s request_id=%s detail=%s", err_type, status_code, req_id, str(oai_err)[:200] if oai_err else str(e)[:200])
                    raise HTTPException(status_code=502, detail={"code": "AI_PROVIDER_ERROR", "provider_status": status_code, "message": "AI provider error"})
        else:
            if not settings.OPENAI_API_KEY:
                ai_status = "AI_NOT_CONFIGURED"
            else:
                try:
                    from openai import OpenAI
                    client = OpenAI(api_key=settings.OPENAI_API_KEY, timeout=30.0, max_retries=0)
                    resp = client.responses.create(model=settings.OPENAI_MODEL, input=data.content)
                    reply_text = resp.output_text if hasattr(resp, "output_text") else str(resp)
                    reply_msg = ConversationMessage(conversation_id=conversation_id, role="assistant", content=reply_text)
                    db.add(reply_msg)
                    conv.updated_at = datetime.utcnow()
                    db.commit()
                    db.refresh(reply_msg)
                    ai_status = "AI_RESPONSE_GENERATED"
                except Exception as e:
                    db.rollback()
                    ai_status = "AI_PROVIDER_ERROR"
                    import logging, os
                    diag_logger = logging.getLogger("provider_diagnostics")
                    status_code = getattr(e, "status_code", None)
                    err_type = type(e).__name__
                    oai_err = getattr(e, "body", None) or getattr(e, "error", None)
                    req_id = getattr(e, "request_id", None) or (getattr(getattr(e, "response", None), "headers", {}) or {}).get("x-request-id")
                    diag_logger.error("provider=%s error: type=%s status=%s request_id=%s detail=%s", settings.AI_PROVIDER, err_type, status_code, req_id, str(oai_err)[:200] if oai_err else str(e)[:200])
                    raise HTTPException(status_code=502, detail={"code": "AI_PROVIDER_ERROR", "provider_status": status_code, "message": "AI provider error"})
    return {"message": msg, "ai_status": ai_status, "emergency_services": emergency_services, "emergency_prompt": emergency_prompt}


@router.post("/agent/conversations/{conversation_id}/retry", status_code=status.HTTP_201_CREATED)
def retry_ai_response(
    conversation_id: int,
    payload: dict,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    # Acquire write lock early to serialize concurrent retries
    conv.updated_at = datetime.utcnow()
    db.flush()
    user_msg_id = payload.get("user_message_id")
    user_msg = db.query(ConversationMessage).filter(
        ConversationMessage.id == user_msg_id,
        ConversationMessage.conversation_id == conversation_id,
        ConversationMessage.role == "user"
    ).first()
    if not user_msg:
        raise HTTPException(status_code=404, detail="User message not found")
    # prevent duplicate: check if an assistant message already follows
    existing = db.query(ConversationMessage).filter(
        ConversationMessage.conversation_id == conversation_id,
        ConversationMessage.role == "assistant",
        ConversationMessage.created_at >= user_msg.created_at
    ).first()
    if existing:
        return {"message": existing, "ai_status": "AI_RESPONSE_GENERATED"}
    ai_status = "not_applicable"
    if not settings.AI_ENABLED:
        ai_status = "AI_UNAVAILABLE"
    elif settings.AI_PROVIDER == "gemini":
        if not settings.GEMINI_API_KEY:
            ai_status = "AI_NOT_CONFIGURED"
        else:
            try:
                from google import genai
                client = genai.Client(api_key=settings.GEMINI_API_KEY, http_options={"retry_options": {"attempts": 1}, "timeout": 30000})
                resp = client.models.generate_content(model=settings.GEMINI_MODEL, contents=user_msg.content)
                reply_text = resp.text if hasattr(resp, "text") else str(resp)
                reply_msg = ConversationMessage(conversation_id=conversation_id, role="assistant", content=reply_text)
                db.add(reply_msg)
                conv.updated_at = datetime.utcnow()
                db.commit()
                db.refresh(reply_msg)
                ai_status = "AI_RESPONSE_GENERATED"
                return {"message": reply_msg, "ai_status": ai_status}
            except Exception as e:
                db.rollback()
                ai_status = "AI_PROVIDER_ERROR"
                import logging
                diag_logger = logging.getLogger("provider_diagnostics")
                status_code = getattr(e, "status_code", None)
                err_type = type(e).__name__
                oai_err = getattr(e, "body", None) or getattr(e, "error", None)
                req_id = getattr(e, "request_id", None)
                diag_logger.error("provider=gemini error: type=%s status=%s request_id=%s detail=%s", err_type, status_code, req_id, str(oai_err)[:200] if oai_err else str(e)[:200])
                raise HTTPException(status_code=502, detail={"code": "AI_PROVIDER_ERROR", "provider_status": status_code, "message": "AI provider error"})
    else:
        if not settings.OPENAI_API_KEY:
            ai_status = "AI_NOT_CONFIGURED"
        else:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=settings.OPENAI_API_KEY, timeout=30.0, max_retries=0)
                resp = client.responses.create(model=settings.OPENAI_MODEL, input=user_msg.content)
                reply_text = resp.output_text if hasattr(resp, "output_text") else str(resp)
                reply_msg = ConversationMessage(conversation_id=conversation_id, role="assistant", content=reply_text)
                db.add(reply_msg)
                conv.updated_at = datetime.utcnow()
                db.commit()
                db.refresh(reply_msg)
                ai_status = "AI_RESPONSE_GENERATED"
                return {"message": reply_msg, "ai_status": ai_status}
            except Exception as e:
                db.rollback()
                ai_status = "AI_PROVIDER_ERROR"
                import logging
                diag_logger = logging.getLogger("provider_diagnostics")
                status_code = getattr(e, "status_code", None)
                err_type = type(e).__name__
                oai_err = getattr(e, "body", None) or getattr(e, "error", None)
                req_id = getattr(e, "request_id", None)
                diag_logger.error("provider=openai error: type=%s status=%s request_id=%s detail=%s", err_type, status_code, req_id, str(oai_err)[:200] if oai_err else str(e)[:200])
                raise HTTPException(status_code=502, detail={"code": "AI_PROVIDER_ERROR", "provider_status": status_code, "message": "AI provider error"})
    return {"message": None, "ai_status": ai_status}

@router.post("/agent/approvals", status_code=status.HTTP_201_CREATED)
def create_approval(
    payload: dict,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    from app.models import AgentApproval
    import json as _j
    tool_name = payload.get("tool_name")
    args = payload.get("arguments", {})
    conv_id = payload.get("conversation_id")
    org_id = current_user.organization_id
    approval = AgentApproval(
        user_id=current_user.id,
        organization_id=org_id,
        conversation_id=conv_id,
        tool_name=tool_name,
        arguments_json=_j.dumps(args),
        summary=payload.get("summary"),
        status="pending",
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)
    return {"id": approval.id, "status": approval.status, "tool_name": approval.tool_name}


@router.get("/agent/approvals")
def list_approvals(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    from app.models import AgentApproval
    rows = db.query(AgentApproval).filter(AgentApproval.user_id == current_user.id).order_by(AgentApproval.created_at.desc()).all()
    return [{"id": a.id, "tool_name": a.tool_name, "status": a.status, "created_at": a.created_at} for a in rows]


@router.get("/agent/approvals/{approval_id}")
def get_approval(
    approval_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    from app.models import AgentApproval
    a = db.query(AgentApproval).filter(AgentApproval.id == approval_id, AgentApproval.user_id == current_user.id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    return {"id": a.id, "tool_name": a.tool_name, "status": a.status, "arguments": a.arguments_json, "summary": a.summary}


@router.post("/agent/approvals/{approval_id}/confirm")
def confirm_approval(
    approval_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    from app.models import AgentApproval
    from app.agent.tool_registry import registry
    from app.agent.tools import register_all
    register_all(registry)
    a = db.query(AgentApproval).filter(AgentApproval.id == approval_id, AgentApproval.user_id == current_user.id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    if a.status != "pending":
        # Return existing result if already executed
        if a.status == "executed":
            return {"id": a.id, "status": a.status, "result": a.result_json}
        raise HTTPException(status_code=400, detail="Approval not pending")
    import json as _j
    # Check expiry
    from datetime import datetime
    if a.expires_at and a.expires_at < datetime.utcnow():
        a.status = "expired"
        db.commit()
        raise HTTPException(status_code=400, detail="Approval expired")
    # Atomic claim: transition pending -> executing
    claimed = db.query(AgentApproval).filter(
        AgentApproval.id == approval_id,
        AgentApproval.user_id == current_user.id,
        AgentApproval.status == "pending",
    ).update({"status": "executing"}, synchronize_session=False)
    db.commit()
    if claimed == 0:
        # Another request claimed it; reload
        a = db.query(AgentApproval).filter(AgentApproval.id == approval_id, AgentApproval.user_id == current_user.id).first()
        if a and a.status == "executed":
            return {"id": a.id, "status": a.status, "result": a.result_json}
        raise HTTPException(status_code=409, detail="Approval already claimed")
    # Reload
    a = db.query(AgentApproval).filter(AgentApproval.id == approval_id).first()
    args = _j.loads(a.arguments_json)
    tool = registry.get(a.tool_name)
    if not tool:
        a.status = "failed"
        a.result_json = _j.dumps({"error": "Unknown tool"})
        db.commit()
        raise HTTPException(status_code=400, detail="Unknown tool")
    # Revalidate authorization at execution time
    if not current_user.is_active:
        a.status = "failed"
        a.result_json = _j.dumps({"error": "User inactive"})
        db.commit()
        raise HTTPException(status_code=403, detail="User inactive")
    if current_user.role.value not in (tool.allowed_roles or []):
        a.status = "failed"
        a.result_json = _j.dumps({"error": "Role not permitted"})
        db.commit()
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if a.organization_id is not None and current_user.organization_id != a.organization_id:
        a.status = "failed"
        a.result_json = _j.dumps({"error": "Organization mismatch"})
        db.commit()
        raise HTTPException(status_code=403, detail="Organization mismatch")
    try:
        result = tool.handler(current_user, db, args)
        a.status = "executed"
        a.executed_at = datetime.utcnow()
        a.result_json = _j.dumps({"ok": True, "data": result})
        # Audit record must be committed in same transaction as execution
        from app.models import AuditEvent
        ev = AuditEvent(user_id=current_user.id, action="agent_tool_executed", resource_type="agent_approval", resource_id=a.id, details=f"tool={a.tool_name} status=executed", success=True)
        db.add(ev)
        db.commit()
        return {"id": a.id, "status": a.status, "result": result}
    except Exception as e:
        db.rollback()
        a.status = "failed"
        a.result_json = _j.dumps({"ok": False, "error": str(e)})
        db.commit()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/agent/approvals/{approval_id}/reject")
def reject_approval(
    approval_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    from app.models import AgentApproval
    a = db.query(AgentApproval).filter(AgentApproval.id == approval_id, AgentApproval.user_id == current_user.id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Approval not found")
    if a.status != "pending":
        raise HTTPException(status_code=400, detail="Approval not pending")
    a.status = "rejected"
    db.commit()
    return {"id": a.id, "status": a.status}
