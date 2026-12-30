import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import type {
  User,
  Organization,
  Service,
  BeneficiaryProfile,
  FamilyMember,
  AssistanceRequest,
  AssistanceRequestDetail,
  RequestStatusHistory,
  CaseNote,
  AdditionalInfoRequest,
  Notification,
  PaginatedResponse,
  AIAnalysisResponse,
  AIStatus,
} from '../types';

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
              const response = await axios.post(`${API_BASE_URL}/auth/refresh`, {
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
  async login(email: string, password: string) {
    return this.client.post('/auth/login', { email, password });
  }

  async refreshToken(refresh_token: string) {
    return this.client.post('/auth/refresh', { refresh_token });
  }

  async logout() {
    return this.client.post('/auth/logout');
  }

  async getCurrentUser() {
    return this.client.get<User>('/auth/me');
  }

  async updateCurrentUser(data: Partial<User>) {
    return this.client.put<User>('/auth/me', data);
  }

  async changePassword(current_password: string, new_password: string) {
    return this.client.put('/auth/me/password', { current_password, new_password });
  }

  // Users (Admin)
  async createUser(data: { email: string; password: string; full_name: string; full_name_en?: string; phone?: string; national_id?: string; date_of_birth?: string; gender?: string; role: User['role']; organization_id?: number }) {
    return this.client.post<User>('/users', data);
  }

  async listUsers(params?: { page?: number; page_size?: number; role?: string; is_active?: boolean }) {
    return this.client.get<PaginatedResponse<User>>('/users', { params });
  }

  async getUser(id: number) {
    return this.client.get<User>(`/users/${id}`);
  }

  async updateUser(id: number, data: Partial<User>) {
    return this.client.put<User>(`/users/${id}`, data);
  }

  async deactivateUser(id: number) {
    return this.client.delete(`/users/${id}`);
  }

  // Organizations
  async createOrganization(data: { name: string; name_en?: string; code: string; description?: string }) {
    return this.client.post<Organization>('/organizations', data);
  }

  async listOrganizations(params?: { page?: number; page_size?: number; is_active?: boolean }) {
    return this.client.get<PaginatedResponse<Organization>>('/organizations', { params });
  }

  async getOrganization(id: number) {
    return this.client.get<Organization>(`/organizations/${id}`);
  }

  async updateOrganization(id: number, data: Partial<Organization>) {
    return this.client.put<Organization>(`/organizations/${id}`, data);
  }

  // Beneficiary Profile
  async getBeneficiaryProfile() {
    return this.client.get<BeneficiaryProfile>('/beneficiary/profile');
  }

  async updateBeneficiaryProfile(data: Partial<BeneficiaryProfile>) {
    return this.client.put<BeneficiaryProfile>('/beneficiary/profile', data);
  }

  // Family Members
  async listFamilyMembers() {
    return this.client.get<FamilyMember[]>('/beneficiary/family');
  }

  async createFamilyMember(data: Omit<FamilyMember, 'id' | 'user_id' | 'created_at' | 'updated_at'>) {
    return this.client.post<FamilyMember>('/beneficiary/family', data);
  }

  async updateFamilyMember(id: number, data: Partial<FamilyMember>) {
    return this.client.put<FamilyMember>(`/beneficiary/family/${id}`, data);
  }

  async deleteFamilyMember(id: number) {
    return this.client.delete(`/beneficiary/family/${id}`);
  }

  // Services
  async createService(data: { name: string; name_en?: string; description?: string; description_en?: string; category: string; eligibility_criteria?: string; required_documents?: string; max_amount?: number; duration_days?: number; requires_approval?: boolean; organization_id: number }) {
    return this.client.post<Service>('/services', data);
  }

  async listServices(params?: { organization_id?: number; is_active?: boolean }) {
    return this.client.get<Service[]>('/services', { params });
  }

  async getService(id: number) {
    return this.client.get<Service>(`/services/${id}`);
  }

  async updateService(id: number, data: Partial<Service>) {
    return this.client.put<Service>(`/services/${id}`, data);
  }

  // Assistance Requests
  async createRequest(data: { service_id: number; need_description: string; need_description_en?: string; additional_info?: string }) {
    return this.client.post<AssistanceRequest>('/requests', data);
  }

  async listRequests(params?: { page?: number; page_size?: number; status?: string }) {
    return this.client.get<PaginatedResponse<AssistanceRequest>>('/requests', { params });
  }

  async getRequest(id: number) {
    return this.client.get<AssistanceRequestDetail>(`/requests/${id}`);
  }

  async updateRequest(id: number, data: Partial<AssistanceRequest>) {
    return this.client.put<AssistanceRequest>(`/requests/${id}`, data);
  }

  async submitRequest(id: number) {
    return this.client.post<AssistanceRequest>(`/requests/${id}/submit`);
  }

  async updateRequestStatus(id: number, status: AssistanceRequest['status'], reason?: string) {
    return this.client.put<AssistanceRequest>(`/requests/${id}/status`, { status, reason });
  }

  async assignRequest(id: number, assigned_worker_id: number) {
    return this.client.put<AssistanceRequest>(`/requests/${id}/assign`, { assigned_worker_id });
  }

  // Case Notes
  async addCaseNote(request_id: number, content: string, is_internal: boolean = true) {
    return this.client.post<CaseNote>(`/requests/${request_id}/notes`, { content, is_internal });
  }

  async listCaseNotes(request_id: number) {
    return this.client.get<CaseNote[]>(`/requests/${request_id}/notes`);
  }

  // Additional Info Requests
  async requestAdditionalInfo(request_id: number, field_name: string, description: string, description_en?: string) {
    return this.client.post<AdditionalInfoRequest>(`/requests/${request_id}/additional-info`, { field_name, description, description_en });
  }

  async respondAdditionalInfo(info_id: number, response: string) {
    return this.client.put<AdditionalInfoRequest>(`/additional-info/${info_id}/respond`, { response });
  }

  // Notifications
  async listNotifications() {
    return this.client.get<Notification[]>('/notifications');
  }

  async markNotificationRead(id: number) {
    return this.client.put(`/notifications/${id}/read`);
  }

  // AI
  async getAIStatus() {
    return this.client.get<AIStatus>('/ai/status');
  }

  async analyzeRequest(request_id: number, force_reanalyze: boolean = false) {
    return this.client.post<AIAnalysisResponse>('/ai/analyze', { request_id, force_reanalyze });
  }

  // Health
  async healthCheck() {
    return this.client.get('/health');
  }
}

export const api = new ApiService();