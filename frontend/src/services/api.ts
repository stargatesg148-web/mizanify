import axios, { AxiosError } from 'axios';
import type { AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import type {
  User,
  Organization,
  Service,
  BeneficiaryProfile,
  FamilyMember,
  Household,
  ServiceRequirement,
  ServiceCategory,
  AssistanceRequest,
  AssistanceRequestDetail,
  RequestTimelineEvent,
  NeedsAssessment,
  NeedRecord,
  AssessmentHistory,
  ServiceMatch,
  CaseNote,
  AdditionalInfoRequest,
  Notification,
  PaginatedResponse,
  AIAnalysisResponse,
  AIStatus,
  PopulationLocation,
  DemographicBucket,
  DemographicCountRow,
  HouseholdBreakdown,
  Person,
  MembershipHistory,
  HouseholdMovement,
  SplitRequest,
  DistributionCampaign,
  DistributionItem,
  AidDistribution,
  DistributionCreateResult,
  PopulationByLocationRow,
  DistributionCoverage,
} from '../types';

export type {
  User,
  Organization,
  Service,
  ServiceRequirement,
  ServiceCategory,
  BeneficiaryProfile,
  FamilyMember,
  Household,
  AssistanceRequest,
  AssistanceRequestDetail,
  RequestTimelineEvent,
  NeedsAssessment,
  NeedRecord,
  AssessmentHistory,
  ServiceMatch,
  RequestStatusHistory,
  CaseNote,
  AdditionalInfoRequest,
  Notification,
  PaginatedResponse,
  AIAnalysisResponse,
  AIStatus,
  PopulationLocation,
  DemographicBucket,
  DemographicCountRow,
  HouseholdBreakdown,
  Person,
  MembershipHistory,
  HouseholdMovement,
  SplitRequest,
  DistributionCampaign,
  DistributionItem,
  AidDistribution,
  DistributionCreateResult,
  PopulationByLocationRow,
  DistributionCoverage,
} from '../types';

export interface Token {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface HouseholdMemberInput {
  full_name: string;
  full_name_en?: string;
  family_relationship?: string | null;
  date_of_birth?: string;
  gender?: string;
  national_id?: string;
  has_disability: boolean;
  disability_details?: string;
  medical_conditions?: string;
  is_dependent: boolean;
  member_status?: string;
  support_needs?: string;
  notes?: string;
}

export interface ServiceInput {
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
  requires_approval?: boolean;
  availability?: string;
  service_code?: string;
  organization_id: number;
}

export interface ServiceRequirementInput {
  title: string;
  title_en?: string;
  description?: string;
  description_en?: string;
  instructions?: string;
  requirement_type?: string;
  is_required?: boolean;
  display_order?: number;
  is_active?: boolean;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api/v1';

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 30000,
    });

    this.client.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        const token = localStorage.getItem('access_token');
        if (token && config.headers) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;

          try {
            const refreshToken = localStorage.getItem('refresh_token');
            if (refreshToken) {
              const response = await axios.post<Token>(`${API_BASE_URL}/auth/refresh`, {
                refresh_token: refreshToken,
              });

              const { access_token, refresh_token } = response.data;
              localStorage.setItem('access_token', access_token);
              localStorage.setItem('refresh_token', refresh_token);

              if (originalRequest.headers) {
                originalRequest.headers.Authorization = `Bearer ${access_token}`;
              }

              return this.client(originalRequest);
            }
          } catch {
            localStorage.removeItem('access_token');
            localStorage.removeItem('refresh_token');
            window.location.href = '/login';
          }
        }

        return Promise.reject(error);
      }
    );
  }

  // Auth
  async login(email: string, password: string): Promise<Token> {
    const response = await this.client.post<Token>('/auth/login', { email, password });
    return response.data;
  }

  async refreshToken(refresh_token: string): Promise<Token> {
    const response = await this.client.post<Token>('/auth/refresh', { refresh_token });
    return response.data;
  }

  async logout(): Promise<void> {
    await this.client.post('/auth/logout');
  }

  async getCurrentUser(): Promise<User> {
    const response = await this.client.get<User>('/auth/me');
    return response.data;
  }

  async updateCurrentUser(data: Partial<User>): Promise<User> {
    const response = await this.client.put<User>('/auth/me', data);
    return response.data;
  }

  async changePassword(current_password: string, new_password: string): Promise<void> {
    await this.client.put('/auth/me/password', { current_password, new_password });
  }

  // Users (Admin)
  async createUser(data: { email: string; password: string; full_name: string; full_name_en?: string; phone?: string; national_id?: string; date_of_birth?: string; gender?: string; role: User['role']; organization_id?: number }): Promise<User> {
    const response = await this.client.post<User>('/users', data);
    return response.data;
  }

  async listUsers(params?: { page?: number; page_size?: number; role?: string; is_active?: boolean; search?: string }): Promise<PaginatedResponse<User>> {
    const response = await this.client.get<PaginatedResponse<User>>('/users', { params });
    return response.data;
  }

  async getUser(id: number): Promise<User> {
    const response = await this.client.get<User>(`/users/${id}`);
    return response.data;
  }

  async updateUser(id: number, data: Partial<User>): Promise<User> {
    const response = await this.client.put<User>(`/users/${id}`, data);
    return response.data;
  }

  async deactivateUser(id: number): Promise<void> {
    await this.client.delete(`/users/${id}`);
  }

  // Organizations
  async createOrganization(data: { name: string; name_en?: string; code: string; description?: string }): Promise<Organization> {
    const response = await this.client.post<Organization>('/organizations', data);
    return response.data;
  }

  async listOrganizations(params?: { page?: number; page_size?: number; is_active?: boolean }): Promise<PaginatedResponse<Organization>> {
    const response = await this.client.get<PaginatedResponse<Organization>>('/organizations', { params });
    return response.data;
  }

  async getOrganization(id: number): Promise<Organization> {
    const response = await this.client.get<Organization>(`/organizations/${id}`);
    return response.data;
  }

  async updateOrganization(id: number, data: Partial<Organization>): Promise<Organization> {
    const response = await this.client.put<Organization>(`/organizations/${id}`, data);
    return response.data;
  }

  // Beneficiary Profile
  async getBeneficiaryProfile(): Promise<BeneficiaryProfile> {
    const response = await this.client.get<BeneficiaryProfile>('/beneficiary/profile');
    return response.data;
  }

  async updateBeneficiaryProfile(data: Partial<BeneficiaryProfile>): Promise<BeneficiaryProfile> {
    const response = await this.client.put<BeneficiaryProfile>('/beneficiary/profile', data);
    return response.data;
  }

  // Family Members
  async listFamilyMembers(): Promise<FamilyMember[]> {
    const response = await this.client.get<FamilyMember[]>('/beneficiary/family');
    return response.data;
  }

  async createFamilyMember(data: Omit<FamilyMember, 'id' | 'user_id' | 'created_at' | 'updated_at'>): Promise<FamilyMember> {
    const response = await this.client.post<FamilyMember>('/beneficiary/family', data);
    return response.data;
  }

  async updateFamilyMember(id: number, data: Partial<FamilyMember>): Promise<FamilyMember> {
    const response = await this.client.put<FamilyMember>(`/beneficiary/family/${id}`, data);
    return response.data;
  }

  async deleteFamilyMember(id: number): Promise<void> {
    await this.client.delete(`/beneficiary/family/${id}`);
  }

  // Households
  async getMyHousehold(): Promise<Household> {
    const response = await this.client.get<Household>('/households/me');
    return response.data;
  }

  async getHousehold(id: number): Promise<Household> {
    const response = await this.client.get<Household>(`/households/${id}`);
    return response.data;
  }

  async updateHousehold(id: number, data: Partial<Household>): Promise<Household> {
    const response = await this.client.put<Household>(`/households/${id}`, data);
    return response.data;
  }

  async listHouseholdMembers(id: number, includeInactive: boolean = false): Promise<FamilyMember[]> {
    const response = await this.client.get<FamilyMember[]>(`/households/${id}/members`, {
      params: { include_inactive: includeInactive },
    });
    return response.data;
  }

  async createHouseholdMember(householdId: number, data: HouseholdMemberInput): Promise<FamilyMember> {
    const response = await this.client.post<FamilyMember>(`/households/${householdId}/members`, data);
    return response.data;
  }

  async updateHouseholdMember(householdId: number, memberId: number, data: Partial<HouseholdMemberInput>): Promise<FamilyMember> {
    const response = await this.client.put<FamilyMember>(`/households/${householdId}/members/${memberId}`, data);
    return response.data;
  }

  async deactivateHouseholdMember(householdId: number, memberId: number): Promise<void> {
    await this.client.delete(`/households/${householdId}/members/${memberId}`);
  }

  // Services
  async createService(data: ServiceInput): Promise<Service> {
    const response = await this.client.post<Service>('/services', data);
    return response.data;
  }

  async listServices(params?: { page?: number; page_size?: number; search?: string; category?: string; status?: string; availability?: string; organization_id?: number; is_active?: boolean }): Promise<PaginatedResponse<Service>> {
    const response = await this.client.get<PaginatedResponse<Service>>('/services', { params });
    return response.data;
  }

  async getService(id: number): Promise<Service> {
    const response = await this.client.get<Service>(`/services/${id}`);
    return response.data;
  }

  async updateService(id: number, data: Partial<ServiceInput>): Promise<Service> {
    const response = await this.client.put<Service>(`/services/${id}`, data);
    return response.data;
  }

  async patchService(id: number, data: Partial<ServiceInput>): Promise<Service> {
    const response = await this.client.patch<Service>(`/services/${id}`, data);
    return response.data;
  }

  async publishService(id: number): Promise<Service> {
    const response = await this.client.post<Service>(`/services/${id}/publish`);
    return response.data;
  }

  async suspendService(id: number): Promise<Service> {
    const response = await this.client.post<Service>(`/services/${id}/suspend`);
    return response.data;
  }

  async archiveService(id: number): Promise<Service> {
    const response = await this.client.post<Service>(`/services/${id}/archive`);
    return response.data;
  }

  async listServiceRequirements(serviceId: number): Promise<ServiceRequirement[]> {
    const response = await this.client.get<ServiceRequirement[]>(`/services/${serviceId}/requirements`);
    return response.data;
  }

  async createServiceRequirement(serviceId: number, data: ServiceRequirementInput): Promise<ServiceRequirement> {
    const response = await this.client.post<ServiceRequirement>(`/services/${serviceId}/requirements`, data);
    return response.data;
  }

  async updateServiceRequirement(serviceId: number, reqId: number, data: Partial<ServiceRequirementInput>): Promise<ServiceRequirement> {
    const response = await this.client.put<ServiceRequirement>(`/services/${serviceId}/requirements/${reqId}`, data);
    return response.data;
  }

  async deactivateServiceRequirement(serviceId: number, reqId: number): Promise<void> {
    await this.client.delete(`/services/${serviceId}/requirements/${reqId}`);
  }

  async listServiceCategories(): Promise<ServiceCategory[]> {
    const response = await this.client.get<ServiceCategory[]>('/service-categories');
    return response.data;
  }

  async createServiceCategory(data: { name: string; name_en?: string; is_active?: boolean }): Promise<ServiceCategory> {
    const response = await this.client.post<ServiceCategory>('/service-categories', data);
    return response.data;
  }

  // Assistance Requests
  async createRequest(data: { service_id: number; need_description: string; need_description_en?: string; additional_info?: string; idempotency_key?: string }): Promise<AssistanceRequest> {
    const response = await this.client.post<AssistanceRequest>('/requests', data);
    return response.data;
  }

  async listRequests(params?: { page?: number; page_size?: number; status?: string; priority?: number; assigned_to_me?: boolean; unassigned?: boolean; assigned_worker_id?: number; search?: string; service_id?: number; date_from?: string; date_to?: string }): Promise<PaginatedResponse<AssistanceRequest>> {
    const response = await this.client.get<PaginatedResponse<AssistanceRequest>>('/requests', { params });
    return response.data;
  }

  async getRequest(id: number): Promise<AssistanceRequestDetail> {
    const response = await this.client.get<AssistanceRequestDetail>(`/requests/${id}`);
    return response.data;
  }

  async updateRequest(id: number, data: Partial<AssistanceRequest>): Promise<AssistanceRequest> {
    const response = await this.client.put<AssistanceRequest>(`/requests/${id}`, data);
    return response.data;
  }

  async submitRequest(id: number): Promise<AssistanceRequest> {
    const response = await this.client.post<AssistanceRequest>(`/requests/${id}/submit`);
    return response.data;
  }

  async updateRequestStatus(id: number, status: AssistanceRequest['status'], reason?: string): Promise<AssistanceRequest> {
    const response = await this.client.put<AssistanceRequest>(`/requests/${id}/status`, { status, reason });
    return response.data;
  }

  async assignRequest(id: number, assigned_worker_id: number, reason?: string): Promise<AssistanceRequest> {
    const response = await this.client.put<AssistanceRequest>(`/requests/${id}/assign`, { assigned_worker_id, reason });
    return response.data;
  }

  // Case Notes
  async addCaseNote(request_id: number, content: string, is_internal: boolean = true): Promise<CaseNote> {
    const response = await this.client.post<CaseNote>(`/requests/${request_id}/notes`, { content, is_internal });
    return response.data;
  }

  async editCaseNote(request_id: number, note_id: number, data: { content?: string; is_internal?: boolean }): Promise<CaseNote> {
    const response = await this.client.put<CaseNote>(`/requests/${request_id}/notes/${note_id}`, data);
    return response.data;
  }

  async listCaseNotes(request_id: number): Promise<CaseNote[]> {
    const response = await this.client.get<CaseNote[]>(`/requests/${request_id}/notes`);
    return response.data;
  }

  async getCaseTimeline(request_id: number): Promise<RequestTimelineEvent[]> {
    const response = await this.client.get<RequestTimelineEvent[]>(`/requests/${request_id}/timeline`);
    return response.data;
  }

  // Needs Assessments (staff-only, informational)
  async createAssessment(data: { organization_id: number; household_id?: number; request_id?: number; information_sources?: string; missing_information?: string; needs?: Array<Partial<NeedRecord>> }): Promise<NeedsAssessment> {
    const response = await this.client.post<NeedsAssessment>('/assessments', data);
    return response.data;
  }

  async listAssessments(params?: { household_id?: number; request_id?: number }): Promise<NeedsAssessment[]> {
    const response = await this.client.get<NeedsAssessment[]>('/assessments', { params });
    return response.data;
  }

  async getAssessment(id: number): Promise<NeedsAssessment> {
    const response = await this.client.get<NeedsAssessment>(`/assessments/${id}`);
    return response.data;
  }

  async updateAssessment(id: number, data: { household_id?: number; request_id?: number; information_sources?: string; missing_information?: string; needs?: Array<Partial<NeedRecord>> }): Promise<NeedsAssessment> {
    const response = await this.client.put<NeedsAssessment>(`/assessments/${id}`, data);
    return response.data;
  }

  async submitAssessment(id: number): Promise<NeedsAssessment> {
    const response = await this.client.post<NeedsAssessment>(`/assessments/${id}/submit`);
    return response.data;
  }

  async reviewAssessment(id: number, reviewer_comments: string, outcome: string): Promise<NeedsAssessment> {
    const response = await this.client.post<NeedsAssessment>(`/assessments/${id}/review`, { reviewer_comments, outcome });
    return response.data;
  }

  async reviseAssessment(id: number): Promise<NeedsAssessment> {
    const response = await this.client.post<NeedsAssessment>(`/assessments/${id}/revise`);
    return response.data;
  }

  async getAssessmentHistory(id: number): Promise<AssessmentHistory[]> {
    const response = await this.client.get<AssessmentHistory[]>(`/assessments/${id}/history`);
    return response.data;
  }

  async getServiceMatches(id: number): Promise<ServiceMatch[]> {
    const response = await this.client.get<ServiceMatch[]>(`/assessments/${id}/service-matches`);
    return response.data;
  }

  // Additional Info Requests
  async requestAdditionalInfo(request_id: number, field_name: string, description: string, description_en?: string): Promise<AdditionalInfoRequest> {
    const response = await this.client.post<AdditionalInfoRequest>(`/requests/${request_id}/additional-info`, { field_name, description, description_en });
    return response.data;
  }

  async respondAdditionalInfo(info_id: number, response: string): Promise<AdditionalInfoRequest> {
    const res = await this.client.put<AdditionalInfoRequest>(`/additional-info/${info_id}/respond`, { response });
    return res.data;
  }

  // Notifications
  async listNotifications(): Promise<Notification[]> {
    const response = await this.client.get<Notification[]>('/notifications');
    return response.data;
  }

  async markNotificationRead(id: number): Promise<void> {
    await this.client.put(`/notifications/${id}/read`);
  }

  // AI
  async getAIStatus(): Promise<AIStatus> {
    const response = await this.client.get<AIStatus>('/ai/status');
    return response.data;
  }

  async analyzeRequest(request_id: number, force_reanalyze: boolean = false): Promise<AIAnalysisResponse> {
    const response = await this.client.post<AIAnalysisResponse>('/ai/analyze', { request_id, force_reanalyze });
    return response.data;
  }

  // Population & Aid Distributions (POP-003 API, POP-005 UI).
  // NOTE: GET /households/{id} and /households/{id}/members resolve to the
  // LEGACY handlers (backend router precedence, POP-003). POP household
  // detail data comes from list + breakdown + demographic-counts endpoints.
  async listLocations(params?: { organization_id?: number; parent_id?: number; location_type?: string; active_only?: boolean }): Promise<PopulationLocation[]> {
    const response = await this.client.get<PopulationLocation[]>('/locations', { params });
    return response.data;
  }

  async getLocation(id: number, organization_id?: number): Promise<PopulationLocation> {
    const response = await this.client.get<PopulationLocation>(`/locations/${id}`, { params: { organization_id } });
    return response.data;
  }

  async createLocation(data: { organization_id?: number; parent_id?: number | null; location_type: string; name: string; name_en?: string; code: string; description?: string }): Promise<PopulationLocation> {
    const response = await this.client.post<PopulationLocation>('/locations', data);
    return response.data;
  }

  async updateLocation(id: number, data: Partial<PopulationLocation>, organization_id?: number): Promise<PopulationLocation> {
    const response = await this.client.put<PopulationLocation>(`/locations/${id}`, data, { params: { organization_id } });
    return response.data;
  }

  async deactivateLocation(id: number): Promise<PopulationLocation> {
    const response = await this.client.post<PopulationLocation>(`/locations/${id}/deactivate`);
    return response.data;
  }

  async listPopulationHouseholds(params?: { organization_id?: number; status?: string }): Promise<Household[]> {
    const response = await this.client.get<Household[]>('/households', { params });
    return response.data;
  }

  async createPopulationHousehold(data: {
    organization_id?: number;
    head_user_id?: number | null;
    initial_location_id?: number | null;
    effective_at?: string;
    demographic_counts?: DemographicBucket[];
    initial_members?: Array<Record<string, unknown>>;
    contact_phone?: string;
    contact_email?: string;
    address?: string;
    city?: string;
    district?: string;
    housing_type?: string;
    housing_status?: string;
    living_conditions?: string;
  }): Promise<Household> {
    const response = await this.client.post<Household>('/households', data);
    return response.data;
  }

  async getHouseholdBreakdown(id: number, as_of?: string): Promise<HouseholdBreakdown> {
    const response = await this.client.get<HouseholdBreakdown>(`/households/${id}/breakdown`, { params: { as_of } });
    return response.data;
  }

  async getDemographicCounts(id: number, as_of?: string): Promise<DemographicCountRow[]> {
    const response = await this.client.get<DemographicCountRow[]>(`/households/${id}/demographic-counts`, { params: { as_of } });
    return response.data;
  }

  async setDemographicCounts(id: number, effective_at: string, buckets: DemographicBucket[], source?: string): Promise<DemographicCountRow[]> {
    const response = await this.client.put<DemographicCountRow[]>(`/households/${id}/demographic-counts`, { effective_at, buckets, source });
    return response.data;
  }

  async listPersons(params?: { organization_id?: number; household_id?: number; search?: string }): Promise<Person[]> {
    const response = await this.client.get<Person[]>('/persons', { params });
    return response.data;
  }

  async getPerson(id: number): Promise<Person> {
    const response = await this.client.get<Person>(`/persons/${id}`);
    return response.data;
  }

  async registerPerson(data: {
    organization_id?: number;
    household_id?: number | null;
    family_relationship?: string | null;
    linked_user_id?: number | null;
    effective_at?: string;
    full_name: string;
    full_name_en?: string;
    date_of_birth?: string | null;
    gender?: string | null;
    national_id?: string | null;
    has_disability?: boolean;
    disability_details?: string;
    medical_conditions?: string;
    is_dependent?: boolean;
    support_needs?: string;
    notes?: string;
  }): Promise<Person> {
    const response = await this.client.post<Person>('/persons', data);
    return response.data;
  }

  async updatePerson(id: number, data: Record<string, unknown>, organization_id?: number): Promise<Person> {
    const response = await this.client.put<Person>(`/persons/${id}`, data, { params: { organization_id } });
    return response.data;
  }

  async deactivatePerson(id: number, organization_id?: number): Promise<Person> {
    const response = await this.client.post<Person>(`/persons/${id}/deactivate`, undefined, { params: { organization_id } });
    return response.data;
  }

  async getPersonMemberships(id: number): Promise<MembershipHistory[]> {
    const response = await this.client.get<MembershipHistory[]>(`/persons/${id}/memberships`);
    return response.data;
  }

  async addMembership(data: { person_id: number; household_id: number; effective_at?: string; family_relationship?: string; reason?: string }): Promise<MembershipHistory> {
    const response = await this.client.post<MembershipHistory>('/memberships', data);
    return response.data;
  }

  async transferMembership(data: { person_id: number; to_household_id: number; effective_at?: string; reason?: string }): Promise<MembershipHistory> {
    const response = await this.client.post<MembershipHistory>('/memberships/transfer', data);
    return response.data;
  }

  async closeMembership(data: { person_id: number; effective_at?: string; reason?: string }): Promise<MembershipHistory> {
    const response = await this.client.post<MembershipHistory>('/memberships/close', data);
    return response.data;
  }

  async recordMovement(householdId: number, data: { location_id: number; effective_at: string; reason?: string; source?: string; source_detail?: string }): Promise<HouseholdMovement> {
    const response = await this.client.post<HouseholdMovement>(`/households/${householdId}/movements`, data);
    return response.data;
  }

  async listMovements(householdId: number): Promise<HouseholdMovement[]> {
    const response = await this.client.get<HouseholdMovement[]>(`/households/${householdId}/movements`);
    return response.data;
  }

  async requestSplit(householdId: number, data: { effective_at: string; member_ids?: number[]; aggregate_allocations?: DemographicBucket[]; proposed_head_user_id?: number | null; destination_location_id?: number | null; reason?: string; source?: string; notes?: string }): Promise<SplitRequest> {
    const response = await this.client.post<SplitRequest>(`/households/${householdId}/split-requests`, data);
    return response.data;
  }

  async getSplitRequest(id: number): Promise<SplitRequest> {
    const response = await this.client.get<SplitRequest>(`/split-requests/${id}`);
    return response.data;
  }

  async approveSplit(id: number): Promise<Household> {
    const response = await this.client.post<Household>(`/split-requests/${id}/approve`);
    return response.data;
  }

  async rejectSplit(id: number, rejection_reason: string): Promise<SplitRequest> {
    const response = await this.client.post<SplitRequest>(`/split-requests/${id}/reject`, { rejection_reason });
    return response.data;
  }

  async listCampaigns(params?: { organization_id?: number; status?: string }): Promise<DistributionCampaign[]> {
    const response = await this.client.get<DistributionCampaign[]>('/distribution-campaigns', { params });
    return response.data;
  }

  async getCampaign(id: number): Promise<DistributionCampaign> {
    const response = await this.client.get<DistributionCampaign>(`/distribution-campaigns/${id}`);
    return response.data;
  }

  async createCampaign(data: { organization_id?: number; name: string; code: string; location_id?: number | null; starts_at?: string | null; ends_at?: string | null; description?: string }): Promise<DistributionCampaign> {
    const response = await this.client.post<DistributionCampaign>('/distribution-campaigns', data);
    return response.data;
  }

  async activateCampaign(id: number): Promise<DistributionCampaign> {
    const response = await this.client.post<DistributionCampaign>(`/distribution-campaigns/${id}/activate`);
    return response.data;
  }

  async closeCampaign(id: number): Promise<DistributionCampaign> {
    const response = await this.client.post<DistributionCampaign>(`/distribution-campaigns/${id}/close`);
    return response.data;
  }

  async listCampaignItems(campaignId: number): Promise<DistributionItem[]> {
    const response = await this.client.get<DistributionItem[]>(`/distribution-campaigns/${campaignId}/items`);
    return response.data;
  }

  async createCampaignItem(campaignId: number, data: { item_name: string; unit: string; planned_quantity?: number | null; service_id?: number | null; notes?: string }): Promise<DistributionItem> {
    const response = await this.client.post<DistributionItem>(`/distribution-campaigns/${campaignId}/items`, data);
    return response.data;
  }

  async recordDistribution(data: {
    campaign_id: number;
    item_id: number;
    household_id: number;
    location_id: number;
    quantity: number;
    distributed_at: string;
    idempotency_key: string;
    family_member_id?: number | null;
    receipt_reference?: string | null;
    assistance_request_id?: number | null;
    notes?: string;
  }): Promise<DistributionCreateResult> {
    const response = await this.client.post<DistributionCreateResult>('/distributions', data);
    return response.data;
  }

  async listDistributions(params?: { organization_id?: number; campaign_id?: number; household_id?: number; status?: string }): Promise<AidDistribution[]> {
    const response = await this.client.get<AidDistribution[]>('/distributions', { params });
    return response.data;
  }

  async getDistribution(id: number): Promise<AidDistribution> {
    const response = await this.client.get<AidDistribution>(`/distributions/${id}`);
    return response.data;
  }

  async voidDistribution(id: number, void_reason: string): Promise<AidDistribution> {
    const response = await this.client.post<AidDistribution>(`/distributions/${id}/void`, { void_reason });
    return response.data;
  }

  async getPopulationByLocation(params?: { organization_id?: number; location_id?: number; as_of?: string }): Promise<PopulationByLocationRow[]> {
    const response = await this.client.get<PopulationByLocationRow[]>('/reports/population/by-location', { params });
    return response.data;
  }

  async getDistributionCoverage(campaign_id: number): Promise<DistributionCoverage> {
    const response = await this.client.get<DistributionCoverage>('/reports/distributions/coverage', { params: { campaign_id } });
    return response.data;
  }

  // Health
  async healthCheck(): Promise<{ status: string; version: string; database: string; ai_enabled: boolean; ai_available: boolean }> {
    const response = await this.client.get('/health');
    return response.data;
  }
  async listConversations(): Promise<any[]> {
    const response = await this.client.get('/agent/conversations');
    return response.data;
  }

  async createConversation(title?: string): Promise<any> {
    const response = await this.client.post('/agent/conversations', { title });
    return response.data;
  }

  async listMessages(conversationId: number): Promise<any[]> {
    const response = await this.client.get(`/agent/conversations/${conversationId}/messages`);
    return response.data;
  }

  async addMessage(conversationId: number, role: string, content: string): Promise<any> {
    const response = await this.client.post(`/agent/conversations/${conversationId}/messages`, { role, content });
    return response.data;
  }
  async retryMessage(conversationId: number, userMessageId: number): Promise<any> {
    const response = await this.client.post(`/agent/conversations/${conversationId}/retry`, { user_message_id: userMessageId });
    return response.data;
  }
  async listApprovals(): Promise<any[]> {
    const response = await this.client.get('/agent/approvals');
    return response.data;
  }

  async createApproval(payload: any): Promise<any> {
    const response = await this.client.post('/agent/approvals', payload);
    return response.data;
  }

  async getApproval(id: number): Promise<any> {
    const response = await this.client.get(`/agent/approvals/${id}`);
    return response.data;
  }

  async confirmApproval(id: number): Promise<any> {
    const response = await this.client.post(`/agent/approvals/${id}/confirm`);
    return response.data;
  }

  async rejectApproval(id: number): Promise<any> {
    const response = await this.client.post(`/agent/approvals/${id}/reject`);
    return response.data;
  }
}

export const api = new ApiService();

/** Extract a human-readable message from an API error (FastAPI `detail`
 *  string, 422 validation array, or axios/network message). POP-005 pages
 *  display backend duplicate/conflict messages (e.g. HTTP 409) verbatim. */
export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((d) => (d && typeof d === 'object' && 'msg' in d ? String((d as { msg: unknown }).msg) : JSON.stringify(d)))
        .join('; ');
    }
    const status = error.response?.status;
    if (status === 400) return 'Request failed (400)';
    if (status === 401) return 'Session expired (401)';
    if (status === 403) return 'Permission denied (403)';
    if (status === 404) return 'Not found (404)';
    if (status === 409) return 'Conflict (409)';
    if (status === 422) return 'Validation failed (422)';
    return error.message || 'Network error';
  }
  return error instanceof Error ? error.message : String(error);
}