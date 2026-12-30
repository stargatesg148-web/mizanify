from datetime import datetime
from typing import Optional, List, TypeVar, Generic
from pydantic import BaseModel, EmailStr, Field, validator
from app.models import UserRole, RequestStatus


T = TypeVar('T', bound=BaseModel)


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: int
    exp: int
    type: str


class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    full_name_en: Optional[str] = None
    phone: Optional[str] = None
    national_id: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole = UserRole.BENEFICIARY
    organization_id: Optional[int] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    full_name_en: Optional[str] = None
    phone: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None
    is_active: Optional[bool] = None


class UserChangePassword(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(UserBase):
    id: int
    role: UserRole
    organization_id: Optional[int]
    is_active: bool
    is_verified: bool
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrganizationBase(BaseModel):
    name: str
    name_en: Optional[str] = None
    code: str
    description: Optional[str] = None


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    name_en: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class OrganizationResponse(OrganizationBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BeneficiaryProfileBase(BaseModel):
    address: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    postal_code: Optional[str] = None
    household_size: int = 1
    monthly_income: Optional[int] = None
    income_source: Optional[str] = None
    housing_type: Optional[str] = None
    has_disability: bool = False
    disability_details: Optional[str] = None
    medical_conditions: Optional[str] = None
    special_circumstances: Optional[str] = None


class BeneficiaryProfileCreate(BeneficiaryProfileBase):
    consent_given: bool = False


class BeneficiaryProfileUpdate(BeneficiaryProfileBase):
    consent_given: Optional[bool] = None


class BeneficiaryProfileResponse(BeneficiaryProfileBase):
    id: int
    user_id: int
    consent_given: bool
    consent_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class FamilyMemberBase(BaseModel):
    full_name: str
    full_name_en: Optional[str] = None
    family_relationship: str
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None
    national_id: Optional[str] = None
    has_disability: bool = False
    disability_details: Optional[str] = None
    medical_conditions: Optional[str] = None
    is_dependent: bool = True
    member_status: str = "active"
    support_needs: Optional[str] = None
    notes: Optional[str] = None


class FamilyMemberCreate(FamilyMemberBase):
    pass


class FamilyMemberUpdate(BaseModel):
    full_name: Optional[str] = None
    full_name_en: Optional[str] = None
    family_relationship: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None
    national_id: Optional[str] = None
    has_disability: Optional[bool] = None
    disability_details: Optional[str] = None
    medical_conditions: Optional[str] = None
    is_dependent: Optional[bool] = None
    member_status: Optional[str] = None
    support_needs: Optional[str] = None
    notes: Optional[str] = None


class FamilyMemberResponse(FamilyMemberBase):
    id: int
    user_id: int
    household_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class HouseholdBase(BaseModel):
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    household_size: Optional[int] = None
    housing_type: Optional[str] = None
    housing_status: Optional[str] = None
    living_conditions: Optional[str] = None
    information_status: str = "not_provided"


class HouseholdCreate(HouseholdBase):
    organization_id: Optional[int] = None


class HouseholdUpdate(BaseModel):
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    household_size: Optional[int] = None
    housing_type: Optional[str] = None
    housing_status: Optional[str] = None
    living_conditions: Optional[str] = None
    information_status: Optional[str] = None
    record_status: Optional[str] = None


class HouseholdResponse(HouseholdBase):
    id: int
    household_reference: str
    primary_beneficiary_id: int
    organization_id: Optional[int] = None
    record_status: str
    created_at: datetime
    updated_at: datetime
    members: List[FamilyMemberResponse] = []

    class Config:
        from_attributes = True


class ServiceBase(BaseModel):
    name: str
    name_en: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    category: str
    department: Optional[str] = None
    coverage_area: Optional[str] = None
    eligibility_criteria: Optional[str] = None
    required_documents: Optional[str] = None
    published_conditions: Optional[str] = None
    contact_info: Optional[str] = None
    internal_notes: Optional[str] = None
    max_amount: Optional[int] = None
    duration_days: Optional[int] = None
    requires_approval: bool = True
    availability: str = "unknown"
    service_code: Optional[str] = None


class ServiceCreate(ServiceBase):
    organization_id: int


class ServiceUpdate(BaseModel):
    name: Optional[str] = None
    name_en: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    category: Optional[str] = None
    department: Optional[str] = None
    coverage_area: Optional[str] = None
    eligibility_criteria: Optional[str] = None
    required_documents: Optional[str] = None
    published_conditions: Optional[str] = None
    contact_info: Optional[str] = None
    internal_notes: Optional[str] = None
    max_amount: Optional[int] = None
    duration_days: Optional[int] = None
    is_active: Optional[bool] = None
    requires_approval: Optional[bool] = None
    availability: Optional[str] = None
    service_code: Optional[str] = None


class ServiceRequirementBase(BaseModel):
    title: str
    title_en: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    instructions: Optional[str] = None
    requirement_type: str = "document"
    is_required: bool = True
    display_order: int = 0
    is_active: bool = True


class ServiceRequirementCreate(ServiceRequirementBase):
    pass


class ServiceRequirementUpdate(BaseModel):
    title: Optional[str] = None
    title_en: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    instructions: Optional[str] = None
    requirement_type: Optional[str] = None
    is_required: Optional[bool] = None
    display_order: Optional[int] = None
    is_active: Optional[bool] = None


class ServiceRequirementResponse(ServiceRequirementBase):
    id: int
    service_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ServiceResponse(ServiceBase):
    id: int
    organization_id: int
    status: str
    is_active: bool
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    requirements: List[ServiceRequirementResponse] = []

    class Config:
        from_attributes = True


class ServiceCategoryBase(BaseModel):
    name: str
    name_en: Optional[str] = None
    is_active: bool = True


class ServiceCategoryCreate(ServiceCategoryBase):
    pass


class ServiceCategoryResponse(ServiceCategoryBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class AssistanceRequestBase(BaseModel):
    service_id: int
    need_description: str
    need_description_en: Optional[str] = None
    additional_info: Optional[str] = None


class AssistanceRequestCreate(AssistanceRequestBase):
    pass


class AssistanceRequestUpdate(BaseModel):
    need_description: Optional[str] = None
    need_description_en: Optional[str] = None
    additional_info: Optional[str] = None


class AssistanceRequestStatusUpdate(BaseModel):
    status: RequestStatus
    reason: Optional[str] = None


class AssistanceRequestAssign(BaseModel):
    assigned_worker_id: int
    reason: Optional[str] = None


class AssistanceRequestResponse(AssistanceRequestBase):
    id: int
    request_number: str
    beneficiary_id: int
    organization_id: int
    assigned_worker_id: Optional[int]
    status: RequestStatus
    priority: int
    ai_summary: Optional[str]
    ai_priority: Optional[int]
    ai_uncertainty: Optional[int]
    ai_flags: Optional[str]
    submitted_at: Optional[datetime]
    reviewed_at: Optional[datetime]
    closed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssistanceRequestDetail(AssistanceRequestResponse):
    beneficiary: Optional[UserResponse] = None
    service: Optional[ServiceResponse] = None
    assigned_worker: Optional[UserResponse] = None
    status_history: List["RequestStatusHistoryResponse"] = []
    assignment_history: List["CaseAssignmentHistoryResponse"] = []
    case_notes: List["CaseNoteResponse"] = []
    additional_info_requests: List["AdditionalInfoRequestResponse"] = []


class CaseAssignmentHistoryResponse(BaseModel):
    id: int
    request_id: int
    assigned_worker_id: Optional[int] = None
    assigned_by: int
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RequestStatusHistoryBase(BaseModel):
    previous_status: Optional[RequestStatus] = None
    new_status: RequestStatus
    reason: Optional[str] = None


class RequestStatusHistoryCreate(RequestStatusHistoryBase):
    pass


class RequestStatusHistoryResponse(RequestStatusHistoryBase):
    id: int
    request_id: int
    changed_by: int
    created_at: datetime

    class Config:
        from_attributes = True


class CaseNoteBase(BaseModel):
    content: str
    is_internal: bool = True


class CaseNoteCreate(CaseNoteBase):
    pass


class CaseNoteUpdate(BaseModel):
    content: Optional[str] = None
    is_internal: Optional[bool] = None


class CaseNoteResponse(CaseNoteBase):
    id: int
    request_id: int
    author_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AdditionalInfoRequestBase(BaseModel):
    field_name: str
    description: str
    description_en: Optional[str] = None


class AdditionalInfoRequestCreate(AdditionalInfoRequestBase):
    pass


class AdditionalInfoRequestResponse(AdditionalInfoRequestBase):
    id: int
    request_id: int
    requested_by: int
    is_satisfied: bool
    response: Optional[str]
    responded_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AdditionalInfoRequestSubmit(BaseModel):
    response: str


class NotificationBase(BaseModel):
    title: str
    title_en: Optional[str] = None
    message: str
    message_en: Optional[str] = None
    type: str
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None


class NotificationCreate(NotificationBase):
    user_id: int


class NotificationResponse(NotificationBase):
    id: int
    user_id: int
    is_read: bool
    read_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ConsentRecordBase(BaseModel):
    consent_type: str
    consent_text: str
    consent_text_en: Optional[str] = None
    version: str


class ConsentRecordCreate(ConsentRecordBase):
    user_id: int
    is_given: bool


class ConsentRecordResponse(ConsentRecordBase):
    id: int
    user_id: int
    is_given: bool
    given_at: Optional[datetime]
    withdrawn_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class AuditEventResponse(BaseModel):
    id: int
    user_id: Optional[int]
    request_id: Optional[int]
    action: str
    resource_type: str
    resource_id: Optional[int]
    details: Optional[str]
    success: bool
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class NeedRecordBase(BaseModel):
    category: str
    description: Optional[str] = None
    reported_need: Optional[str] = None
    source: str = "reported"
    date_reported: Optional[datetime] = None
    member_id: Optional[int] = None
    explanation: Optional[str] = None
    status: str = "reported"
    reviewer_observations: Optional[str] = None
    missing_info: Optional[str] = None


class NeedRecordCreate(NeedRecordBase):
    pass


class NeedRecordUpdate(BaseModel):
    category: Optional[str] = None
    description: Optional[str] = None
    reported_need: Optional[str] = None
    source: Optional[str] = None
    date_reported: Optional[datetime] = None
    member_id: Optional[int] = None
    explanation: Optional[str] = None
    status: Optional[str] = None
    reviewer_observations: Optional[str] = None
    missing_info: Optional[str] = None


class NeedRecordResponse(NeedRecordBase):
    id: int
    assessment_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssessmentHistoryResponse(BaseModel):
    id: int
    assessment_id: int
    previous_status: Optional[str] = None
    new_status: str
    changed_by: int
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class NeedsAssessmentBase(BaseModel):
    household_id: Optional[int] = None
    request_id: Optional[int] = None
    information_sources: Optional[str] = None
    missing_information: Optional[str] = None


class NeedsAssessmentCreate(NeedsAssessmentBase):
    organization_id: int
    needs: List[NeedRecordCreate] = []


class NeedsAssessmentUpdate(BaseModel):
    household_id: Optional[int] = None
    request_id: Optional[int] = None
    information_sources: Optional[str] = None
    missing_information: Optional[str] = None
    needs: Optional[List[NeedRecordCreate]] = None


class ReviewerFindings(BaseModel):
    reviewer_comments: str
    outcome: str


class NeedsAssessmentResponse(NeedsAssessmentBase):
    id: int
    organization_id: int
    author_id: int
    status: str
    revision: int
    revision_of_id: Optional[int] = None
    reviewer_comments: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    needs: List[NeedRecordResponse] = []
    history: List[AssessmentHistoryResponse] = []

    class Config:
        from_attributes = True


class ServiceMatchResponse(BaseModel):
    service_id: int
    name: str
    category: str
    availability: str
    status: str
    coverage_area: Optional[str] = None
    reason: str
    unmet_requirements: List[str] = []


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class AIAnalysisRequest(BaseModel):
    request_id: int
    force_reanalyze: bool = False


class AIAnalysisResponse(BaseModel):
    summary: str
    needs_mentioned: List[str]
    constraints_circumstances: List[str]
    missing_info: List[str]
    discrepancies: List[str]
    proposed_priority: int
    priority_reasons: List[str]
    uncertainty_level: int
    needs_human_review: List[str]
    analysis_timestamp: datetime
    model_used: str


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    ai_enabled: bool
    ai_available: bool


AssistanceRequestDetail.update_forward_refs()