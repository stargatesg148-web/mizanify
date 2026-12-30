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
  // POP-003: a person exists independently of any login account. user_id is
  // the person's OWN optional account link, or null when they have none.
  user_id: number | null;
  organization_id?: number | null;
  household_id?: number | null;
  full_name: string;
  full_name_en?: string | null;
  family_relationship?: string | null;
  date_of_birth?: string | null;
  gender?: string | null;
  national_id?: string | null;
  has_disability: boolean;
  disability_details?: string | null;
  medical_conditions?: string | null;
  is_dependent: boolean;
  member_status: string;
  support_needs?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Household {
  id: number;
  household_reference: string;
  // POP-002/003: head is optional. A household may have no registered head
  // (aggregate-only / headless), and one beneficiary account may head many.
  primary_beneficiary_id: number | null;
  organization_id?: number | null;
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

export interface NeedRecord {
  id: number;
  assessment_id: number;
  category: string;
  description?: string;
  reported_need?: string;
  source: string;
  date_reported?: string;
  member_id?: number;
  explanation?: string;
  status: string;
  reviewer_observations?: string;
  missing_info?: string;
  created_at: string;
  updated_at: string;
}

export interface AssessmentHistory {
  id: number;
  assessment_id: number;
  previous_status?: string;
  new_status: string;
  changed_by: number;
  reason?: string;
  created_at: string;
}

export interface NeedsAssessment {
  id: number;
  household_id?: number;
  request_id?: number;
  organization_id: number;
  author_id: number;
  status: string;
  revision: number;
  revision_of_id?: number;
  information_sources?: string;
  missing_information?: string;
  reviewer_comments?: string;
  created_at: string;
  updated_at: string;
  needs: NeedRecord[];
  history: AssessmentHistory[];
}

export interface ServiceMatch {
  service_id: number;
  name: string;
  category: string;
  availability: string;
  status: string;
  coverage_area?: string;
  reason: string;
  unmet_requirements: string[];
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

// ---------------------------------------------------------------------------
// POP-003 Population & Distribution (POP-005 frontend integration)
// ---------------------------------------------------------------------------

export const POP_AGE_GROUPS = ['0-4', '5-11', '12-17', '18-24', '25-59', '60+', 'unknown'] as const;
export type PopAgeGroup = (typeof POP_AGE_GROUPS)[number];
export type PopSex = 'female' | 'male' | 'unknown';

export interface PopulationLocation {
  id: number;
  organization_id: number;
  parent_id: number | null;
  location_type: string;
  name: string;
  name_en?: string | null;
  code: string;
  description?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DemographicBucket {
  age_group: string;
  sex: string;
  count: number;
}

export interface DemographicCountRow {
  id: number;
  household_id: number;
  age_group: string;
  sex: string;
  count: number;
  effective_from: string;
  effective_to: string | null;
}

export interface HouseholdBreakdown {
  household_id: number;
  named_head: number;
  named_members: number;
  named_total: number;
  aggregate_total: number;
  total: number;
  age_groups: Record<string, { named: number; aggregate: number }>;
  location_id: number | null;
}

export type Person = FamilyMember;

export interface MembershipHistory {
  id: number;
  organization_id: number;
  household_id: number;
  family_member_id: number | null;
  head_user_id: number | null;
  effective_from: string;
  effective_to: string | null;
  reason?: string | null;
  source?: string | null;
}

export interface HouseholdMovement {
  id: number;
  organization_id: number;
  household_id: number;
  location_id: number;
  effective_from: string;
  effective_to: string | null;
  reason?: string | null;
  source?: string | null;
  source_detail?: string | null;
  recorded_by: number;
  created_at: string;
}

export interface SplitRequest {
  id: number;
  organization_id: number;
  parent_household_id: number;
  status: string;
  proposed_head_user_id: number | null;
  destination_location_id: number | null;
  member_ids_json: string;
  aggregate_allocations_json?: string | null;
  effective_at: string;
  reason?: string | null;
  source?: string | null;
  requested_by: number;
  reviewed_by?: number | null;
  reviewed_at?: string | null;
  rejection_reason?: string | null;
  result_child_household_id?: number | null;
  created_at: string;
  updated_at: string;
}

export interface DistributionCampaign {
  id: number;
  organization_id: number;
  name: string;
  name_en?: string | null;
  code: string;
  location_id?: number | null;
  starts_at?: string | null;
  ends_at?: string | null;
  status: string;
  description?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DistributionItem {
  id: number;
  organization_id: number;
  campaign_id: number;
  service_id?: number | null;
  item_name: string;
  unit: string;
  planned_quantity?: number | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AidDistribution {
  id: number;
  organization_id: number;
  campaign_id: number;
  item_id: number;
  household_id: number;
  family_member_id?: number | null;
  assistance_request_id?: number | null;
  location_id: number;
  location_name_snapshot: string;
  location_period_id?: number | null;
  quantity: number;
  distributed_at: string;
  distributed_by: number;
  receipt_reference?: string | null;
  idempotency_key: string;
  status: string;
  void_reason?: string | null;
  created_at: string;
}

export interface DistributionCreateResult {
  distribution: AidDistribution;
  replayed: boolean;
  warnings: string[];
}

export interface PopulationByLocationRow {
  location_id: number;
  households: number;
  named_total: number;
  aggregate_total: number;
  total: number;
  location_name?: string | null;
}

export interface DistributionCoverage {
  campaign_id: number;
  denominator_count: number;
  received_count: number;
  not_received_count: number;
  denominator_household_ids: number[];
  received_household_ids: number[];
  not_received_household_ids: number[];
}