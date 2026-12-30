export interface User {
  id: number;
  email: string;
  full_name: string;
  full_name_en?: string;
  phone?: string;
  national_id?: string;
  date_of_birth?: string;
  gender?: string;
  role: 'beneficiary' | 'case_worker' | 'supervisor' | 'org_admin' | 'platform_admin';
  organization_id?: number;
  is_active: boolean;
  is_verified: boolean;
  last_login?: string;
  created_at: string;
  updated_at: string;
  beneficiary_profile?: BeneficiaryProfile;
}

export interface Organization {
  id: number;
  name: string;
  name_en?: string;
  code: string;
  description?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ServiceRequirement {
  id: number;
  service_id: number;
  title: string;
  title_en?: string;
  description?: string;
  description_en?: string;
  instructions?: string;
  requirement_type: string;
  is_required: boolean;
  display_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Service {
  id: number;
  organization_id: number;
  service_code?: string;
  name: string;
  name_en?: string;
  description?: string;
  description_en?: string;
  category: string;
  department?: string;
  coverage_area?: string;
  eligibility_criteria?: string;
  required_documents?: string;
  published_conditions?: string;
  contact_info?: string;
  internal_notes?: string;
  max_amount?: number;
  duration_days?: number;
  status: string;
  availability: string;
  is_active: boolean;
  requires_approval: boolean;
  created_by?: number;
  created_at: string;
  updated_at: string;
  requirements?: ServiceRequirement[];
}

export interface ServiceCategory {
  id: number;
  name: string;
  name_en?: string;
  is_active: boolean;
  created_at: string;
}

export interface BeneficiaryProfile {
  id: number;
  user_id: number;
  address?: string;
  city?: string;
  district?: string;
  postal_code?: string;
  household_size: number;
  monthly_income?: number;
  income_source?: string;
  housing_type?: string;
  has_disability: boolean;
  disability_details?: string;
  medical_conditions?: string;
  special_circumstances?: string;
  consent_given: boolean;
  consent_date?: string;
  created_at: string;
  updated_at: string;
}

export interface FamilyMember {
  id: number;
  user_id: number;
  household_id?: number;
  full_name: string;
  full_name_en?: string;
  family_relationship: string;
  date_of_birth?: string;
  gender?: string;
  national_id?: string;
  has_disability: boolean;
  disability_details?: string;
  medical_conditions?: string;
  is_dependent: boolean;
  member_status: string;
  support_needs?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface Household {
  id: number;
  household_reference: string;
  primary_beneficiary_id: number;
  organization_id?: number;
  contact_phone?: string;
  contact_email?: string;
  address?: string;
  city?: string;
  district?: string;
  household_size?: number;
  housing_type?: string;
  housing_status?: string;
  living_conditions?: string;
  information_status: string;
  record_status: string;
  created_at: string;
  updated_at: string;
  members: FamilyMember[];
}

export interface AssistanceRequest {
  id: number;
  request_number: string;
  beneficiary_id: number;
  service_id: number;
  organization_id: number;
  assigned_worker_id?: number;
  status: 'draft' | 'submitted' | 'under_verification' | 'additional_info_required' | 'under_human_review' | 'in_follow_up' | 'closed' | 'cancelled';
  priority: number;
  need_description: string;
  need_description_en?: string;
  additional_info?: string;
  ai_summary?: string;
  ai_priority?: number;
  ai_uncertainty?: number;
  ai_flags?: string;
  submitted_at?: string;
  reviewed_at?: string;
  closed_at?: string;
  created_at: string;
  updated_at: string;
  beneficiary?: User;
  service?: Service;
  assigned_worker?: User;
}

export interface AssistanceRequestDetail extends AssistanceRequest {
  beneficiary?: User;
  service?: Service;
  assigned_worker?: User;
  status_history?: RequestStatusHistory[];
  assignment_history?: CaseAssignmentHistory[];
  case_notes?: CaseNote[];
  additional_info_requests?: AdditionalInfoRequest[];
}

export interface CaseAssignmentHistory {
  id: number;
  request_id: number;
  assigned_worker_id?: number;
  assigned_by: number;
  reason?: string;
  created_at: string;
  assigned_worker?: User;
  assigned_by_user?: User;
}

export interface RequestTimelineEvent {
  type: string;
  at: string;
  actor_id?: number;
  title: string;
  detail?: string;
  is_internal: boolean;
}

export interface RequestStatusHistory {
  id: number;
  request_id: number;
  previous_status?: string;
  new_status: string;
  changed_by: number;
  reason?: string;
  created_at: string;
  changed_by_user?: User;
}

export interface CaseNote {
  id: number;
  request_id: number;
  author_id: number;
  content: string;
  is_internal: boolean;
  created_at: string;
  updated_at: string;
  author?: User;
}

export interface AdditionalInfoRequest {
  id: number;
  request_id: number;
  requested_by: number;
  field_name: string;
  description: string;
  description_en?: string;
  is_satisfied: boolean;
  response?: string;
  responded_at?: string;
  created_at: string;
  updated_at: string;
}

export interface Notification {
  id: number;
  user_id: number;
  title: string;
  title_en?: string;
  message: string;
  message_en?: string;
  type: string;
  reference_type?: string;
  reference_id?: number;
  is_read: boolean;
  read_at?: string;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AIAnalysisResponse {
  summary: string;
  needs_mentioned: string[];
  constraints_circumstances: string[];
  missing_info: string[];
  discrepancies: string[];
  proposed_priority: number;
  priority_reasons: string[];
  uncertainty_level: number;
  needs_human_review: string[];
  analysis_timestamp: string;
  model_used: string;
  error?: string;
}

export interface AIStatus {
  enabled: boolean;
  configured: boolean;
  available: boolean;
  model?: string;
}