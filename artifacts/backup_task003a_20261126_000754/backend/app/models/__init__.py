import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, Enum, Boolean,
    Table, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship, validates
from app.db.session import Base


class UserRole(str, enum.Enum):
    BENEFICIARY = "beneficiary"
    CASE_WORKER = "case_worker"
    SUPERVISOR = "supervisor"
    ORG_ADMIN = "org_admin"
    PLATFORM_ADMIN = "platform_admin"


class RequestStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_VERIFICATION = "under_verification"
    ADDITIONAL_INFO_REQUIRED = "additional_info_required"
    UNDER_HUMAN_REVIEW = "under_human_review"
    IN_FOLLOW_UP = "in_follow_up"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True)
    name_en = Column(String(255), nullable=True)
    code = Column(String(50), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    users = relationship("User", back_populates="organization")
    services = relationship("Service", back_populates="organization")
    assistance_requests = relationship("AssistanceRequest", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    full_name_en = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    national_id = Column(String(50), nullable=True, unique=True, index=True)
    date_of_birth = Column(DateTime, nullable=True)
    gender = Column(String(20), nullable=True)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.BENEFICIARY, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    last_login = Column(DateTime, nullable=True)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    organization = relationship("Organization", back_populates="users")
    beneficiary_profile = relationship("BeneficiaryProfile", back_populates="user", uselist=False)
    household = relationship("Household", back_populates="primary_beneficiary", uselist=False, foreign_keys="Household.primary_beneficiary_id")
    family_members = relationship("FamilyMember", back_populates="user")
    assistance_requests = relationship("AssistanceRequest", foreign_keys="AssistanceRequest.beneficiary_id", back_populates="beneficiary")
    case_notes = relationship("CaseNote", back_populates="author")
    status_history = relationship("RequestStatusHistory", back_populates="changed_by_user")
    notifications = relationship("Notification", back_populates="user")
    audit_events = relationship("AuditEvent", back_populates="user")

    __table_args__ = (
        Index("ix_users_org_role", "organization_id", "role"),
    )


class BeneficiaryProfile(Base):
    __tablename__ = "beneficiary_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    address = Column(Text, nullable=True)
    city = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)
    household_size = Column(Integer, default=1, nullable=False)
    monthly_income = Column(Integer, nullable=True)
    income_source = Column(String(100), nullable=True)
    housing_type = Column(String(50), nullable=True)
    has_disability = Column(Boolean, default=False, nullable=False)
    disability_details = Column(Text, nullable=True)
    medical_conditions = Column(Text, nullable=True)
    special_circumstances = Column(Text, nullable=True)
    consent_given = Column(Boolean, default=False, nullable=False)
    consent_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="beneficiary_profile")


class FamilyMember(Base):
    __tablename__ = "family_members"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=True, index=True)
    full_name = Column(String(255), nullable=False)
    full_name_en = Column(String(255), nullable=True)
    family_relationship = Column(String(50), nullable=False)
    date_of_birth = Column(DateTime, nullable=True)
    gender = Column(String(20), nullable=True)
    national_id = Column(String(50), nullable=True)
    has_disability = Column(Boolean, default=False, nullable=False)
    disability_details = Column(Text, nullable=True)
    medical_conditions = Column(Text, nullable=True)
    is_dependent = Column(Boolean, default=True, nullable=False)
    member_status = Column(String(20), default="active", nullable=False, index=True)
    support_needs = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="family_members")
    household = relationship("Household", back_populates="members")


class Household(Base):
    __tablename__ = "households"

    id = Column(Integer, primary_key=True, index=True)
    household_reference = Column(String(50), nullable=False, unique=True, index=True)
    primary_beneficiary_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    contact_phone = Column(String(50), nullable=True)
    contact_email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    city = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    household_size = Column(Integer, nullable=True)
    housing_type = Column(String(50), nullable=True)
    housing_status = Column(String(50), nullable=True)
    living_conditions = Column(Text, nullable=True)
    information_status = Column(String(20), default="not_provided", nullable=False)
    record_status = Column(String(20), default="active", nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    primary_beneficiary = relationship("User", foreign_keys=[primary_beneficiary_id])
    organization = relationship("Organization")
    members = relationship("FamilyMember", back_populates="household")

    __table_args__ = (
        Index("ix_households_org_status", "organization_id", "record_status"),
    )


class Service(Base):
    __tablename__ = "services"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    service_code = Column(String(50), nullable=True, unique=True, index=True)
    name = Column(String(255), nullable=False)
    name_en = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    description_en = Column(Text, nullable=True)
    category = Column(String(100), nullable=False, index=True)
    department = Column(String(150), nullable=True)
    coverage_area = Column(String(255), nullable=True)
    eligibility_criteria = Column(Text, nullable=True)
    required_documents = Column(Text, nullable=True)
    published_conditions = Column(Text, nullable=True)
    contact_info = Column(Text, nullable=True)
    internal_notes = Column(Text, nullable=True)
    max_amount = Column(Integer, nullable=True)
    duration_days = Column(Integer, nullable=True)
    status = Column(String(20), default="draft", nullable=False, index=True)
    availability = Column(String(20), default="unknown", nullable=False)
    is_active = Column(Boolean, default=False, nullable=False)
    requires_approval = Column(Boolean, default=True, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    organization = relationship("Organization", back_populates="services")
    assistance_requests = relationship("AssistanceRequest", back_populates="service")
    requirements = relationship("ServiceRequirement", back_populates="service", order_by="ServiceRequirement.display_order")

    __table_args__ = (
        Index("ix_services_org_status", "organization_id", "status"),
    )


class ServiceCategory(Base):
    __tablename__ = "service_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    name_en = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("name", name="uq_service_category_name"),
    )


class ServiceRequirement(Base):
    __tablename__ = "service_requirements"

    id = Column(Integer, primary_key=True, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    title_en = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    description_en = Column(Text, nullable=True)
    instructions = Column(Text, nullable=True)
    requirement_type = Column(String(50), nullable=False, default="document")
    is_required = Column(Boolean, default=True, nullable=False)
    display_order = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    service = relationship("Service", back_populates="requirements")

    __table_args__ = (
        Index("ix_service_requirements_service_order", "service_id", "display_order"),
    )


class AssistanceRequest(Base):
    __tablename__ = "assistance_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_number = Column(String(50), nullable=False, unique=True, index=True)
    beneficiary_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    assigned_worker_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    status = Column(Enum(RequestStatus), nullable=False, default=RequestStatus.DRAFT, index=True)
    priority = Column(Integer, default=0, nullable=False)
    need_description = Column(Text, nullable=False)
    need_description_en = Column(Text, nullable=True)
    additional_info = Column(Text, nullable=True)
    ai_summary = Column(Text, nullable=True)
    ai_priority = Column(Integer, nullable=True)
    ai_uncertainty = Column(Integer, nullable=True)
    ai_flags = Column(Text, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    beneficiary = relationship("User", foreign_keys=[beneficiary_id], back_populates="assistance_requests")
    service = relationship("Service", back_populates="assistance_requests")
    organization = relationship("Organization", back_populates="assistance_requests")
    assigned_worker = relationship("User", foreign_keys=[assigned_worker_id])
    status_history = relationship("RequestStatusHistory", back_populates="request", order_by="RequestStatusHistory.created_at")
    assignment_history = relationship("CaseAssignmentHistory", back_populates="request", order_by="CaseAssignmentHistory.created_at")
    case_notes = relationship("CaseNote", back_populates="request")
    documents = relationship("RequestDocument", back_populates="request")
    additional_info_requests = relationship("AdditionalInfoRequest", back_populates="request")
    audit_events = relationship("AuditEvent", back_populates="request")

    __table_args__ = (
        Index("ix_requests_org_status", "organization_id", "status"),
        Index("ix_requests_worker_status", "assigned_worker_id", "status"),
    )


class RequestStatusHistory(Base):
    __tablename__ = "request_status_history"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=False, index=True)
    previous_status = Column(Enum(RequestStatus), nullable=True)
    new_status = Column(Enum(RequestStatus), nullable=False, index=True)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    request = relationship("AssistanceRequest", back_populates="status_history")
    changed_by_user = relationship("User", back_populates="status_history")


class CaseNote(Base):
    __tablename__ = "case_notes"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content = Column(Text, nullable=False)
    is_internal = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    request = relationship("AssistanceRequest", back_populates="case_notes")
    author = relationship("User", back_populates="case_notes")


class CaseAssignmentHistory(Base):
    __tablename__ = "case_assignment_history"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=False, index=True)
    assigned_worker_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    request = relationship("AssistanceRequest", back_populates="assignment_history")
    assigned_worker = relationship("User", foreign_keys=[assigned_worker_id])
    assigned_by_user = relationship("User", foreign_keys=[assigned_by])


class AdditionalInfoRequest(Base):
    __tablename__ = "additional_info_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=False, index=True)
    requested_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    field_name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    description_en = Column(Text, nullable=True)
    is_satisfied = Column(Boolean, default=False, nullable=False)
    response = Column(Text, nullable=True)
    responded_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    request = relationship("AssistanceRequest", back_populates="additional_info_requests")


class RequestDocument(Base):
    __tablename__ = "request_documents"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(100), nullable=True)
    file_size = Column(Integer, nullable=True)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    document_type = Column(String(100), nullable=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    request = relationship("AssistanceRequest", back_populates="documents")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    title_en = Column(String(255), nullable=True)
    message = Column(Text, nullable=False)
    message_en = Column(Text, nullable=True)
    type = Column(String(50), nullable=False)
    reference_type = Column(String(50), nullable=True)
    reference_id = Column(Integer, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="notifications")


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    consent_type = Column(String(100), nullable=False)
    consent_text = Column(Text, nullable=False)
    consent_text_en = Column(Text, nullable=True)
    is_given = Column(Boolean, default=False, nullable=False)
    given_at = Column(DateTime, nullable=True)
    withdrawn_at = Column(DateTime, nullable=True)
    version = Column(String(20), nullable=False)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "consent_type", "version", name="uq_user_consent_version"),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), nullable=False)
    resource_id = Column(Integer, nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    success = Column(Boolean, default=True, nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="audit_events")
    request = relationship("AssistanceRequest", back_populates="audit_events")

    __table_args__ = (
        Index("ix_audit_action_created", "action", "created_at"),
        Index("ix_audit_user_created", "user_id", "created_at"),
    )


class NeedsAssessment(Base):
    __tablename__ = "needs_assessments"

    id = Column(Integer, primary_key=True, index=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=True, index=True)
    request_id = Column(Integer, ForeignKey("assistance_requests.id"), nullable=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(20), default="draft", nullable=False, index=True)
    revision = Column(Integer, default=1, nullable=False)
    revision_of_id = Column(Integer, ForeignKey("needs_assessments.id"), nullable=True)
    information_sources = Column(Text, nullable=True)
    missing_information = Column(Text, nullable=True)
    reviewer_comments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    household = relationship("Household")
    request = relationship("AssistanceRequest")
    organization = relationship("Organization")
    author = relationship("User", foreign_keys=[author_id])
    needs = relationship("NeedRecord", back_populates="assessment", cascade="all, delete-orphan")
    history = relationship("AssessmentHistory", back_populates="assessment", order_by="AssessmentHistory.created_at")

    __table_args__ = (
        Index("ix_needs_assessments_org_status", "organization_id", "status"),
    )


class NeedRecord(Base):
    __tablename__ = "need_records"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("needs_assessments.id"), nullable=False, index=True)
    category = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    reported_need = Column(Text, nullable=True)
    source = Column(String(30), nullable=False, default="reported")
    date_reported = Column(DateTime, nullable=True)
    member_id = Column(Integer, ForeignKey("family_members.id"), nullable=True)
    explanation = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="reported")
    reviewer_observations = Column(Text, nullable=True)
    missing_info = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    assessment = relationship("NeedsAssessment", back_populates="needs")
    member = relationship("FamilyMember")

    __table_args__ = (
        Index("ix_need_records_assessment_category", "assessment_id", "category"),
    )


class AssessmentHistory(Base):
    __tablename__ = "assessment_history"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("needs_assessments.id"), nullable=False, index=True)
    previous_status = Column(String(20), nullable=True)
    new_status = Column(String(20), nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    assessment = relationship("NeedsAssessment", back_populates="history")
    changed_by_user = relationship("User", foreign_keys=[changed_by])