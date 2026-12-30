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
  CaseNote,
  AdditionalInfoRequest,
  Notification,
  PaginatedResponse,
  AIAnalysisResponse,
  AIStatus,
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
  RequestStatusHistory,
  CaseNote,
  AdditionalInfoRequest,
  Notification,
  PaginatedResponse,
  AIAnalysisResponse,
  AIStatus,
} from '../types';

export interface Token {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface HouseholdMemberInput {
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

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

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

  async listUsers(params?: { page?: number; page_size?: number; role?: string; is_active?: boolean }): Promise<PaginatedResponse<User>> {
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
  async createRequest(data: { service_id: number; need_description: string; need_description_en?: string; additional_info?: string }): Promise<AssistanceRequest> {
    const response = await this.client.post<AssistanceRequest>('/requests', data);
    return response.data;
  }

  async listRequests(params?: { page?: number; page_size?: number; status?: string; priority?: number; assigned_to_me?: boolean; unassigned?: boolean; assigned_worker_id?: number; search?: string }): Promise<PaginatedResponse<AssistanceRequest>> {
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

  // Health
  async healthCheck(): Promise<{ status: string; version: string; database: string; ai_enabled: boolean; ai_available: boolean }> {
    const response = await this.client.get('/health');
    return response.data;
  }
}

export const api = new ApiService();