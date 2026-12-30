import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useEffect } from 'react';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { LanguageProvider, useLanguage } from './contexts/LanguageContext';
import Layout from './components/layout/Layout';
import LoginPage from './pages/LoginPage';
import BeneficiaryDashboard from './pages/beneficiary/Dashboard';
import BeneficiaryProfile from './pages/beneficiary/Profile';
import BeneficiaryHousehold from './pages/beneficiary/Household';
import BeneficiaryFamily from './pages/beneficiary/Family';
import BeneficiaryServices from './pages/beneficiary/Services';
import BeneficiaryServiceDetail from './pages/beneficiary/ServiceDetail';
import BeneficiaryNewRequest from './pages/beneficiary/NewRequest';
import BeneficiaryMyRequests from './pages/beneficiary/MyRequests';
import BeneficiaryRequestDetail from './pages/beneficiary/RequestDetail';
import BeneficiaryNotifications from './pages/beneficiary/Notifications';
import AgentChat from './pages/AgentChat';
import CaseWorkerDashboard from './pages/caseworker/Dashboard';
import CaseWorkerCases from './pages/caseworker/Cases';
import CaseWorkerCaseDetail from './pages/caseworker/CaseDetail';
import CaseWorkerSearch from './pages/caseworker/Search';
import Assessments from './pages/caseworker/Assessments';
import AssessmentDetail from './pages/caseworker/AssessmentDetail';
import OrgAdminDashboard from './pages/orgadmin/Dashboard';
import OrgAdminUsers from './pages/orgadmin/Users';
import OrgAdminServices from './pages/orgadmin/Services';
import OrgAdminSettings from './pages/orgadmin/Settings';
import PopulationOverview from './pages/population/PopulationOverview';
import PopulationLocations from './pages/population/Locations';
import PopulationHouseholds from './pages/population/HouseholdList';
import PopulationHouseholdDetail from './pages/population/HouseholdDetail';
import PopulationPersons from './pages/population/PersonList';
import PopulationPersonDetail from './pages/population/PersonDetail';
import PopulationDistributions from './pages/population/Distributions';
import { LoadingSpinner } from './components/ui/LoadingSpinner';
import './index.css';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoute({ children, allowedRoles }: { children: React.ReactNode; allowedRoles: string[] }) {
  const { user, loading } = useAuth();
  const { t } = useLanguage();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4">
        <div className="text-center">
          <h1 className="text-2xl font-bold text-secondary-900 mb-2">{t('accessDenied')}</h1>
          <p className="text-secondary-600">{t('insufficientPermissions')}</p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

function AppRoutes() {
  const { user } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <LoginPage />} />
      
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        
        <Route element={
          <ProtectedRoute allowedRoles={['beneficiary']}>
            <Outlet />
          </ProtectedRoute>
        }>
          <Route path="dashboard" element={<BeneficiaryDashboard />} />
          <Route path="profile" element={<BeneficiaryProfile />} />
          <Route path="household" element={<BeneficiaryHousehold />} />
          <Route path="family" element={<BeneficiaryFamily />} />
          <Route path="services" element={<BeneficiaryServices />} />
          <Route path="services/:id" element={<BeneficiaryServiceDetail />} />
          <Route path="requests/new" element={<BeneficiaryNewRequest />} />
          <Route path="requests" element={<BeneficiaryMyRequests />} />
          <Route path="requests/:id" element={<BeneficiaryRequestDetail />} />
          <Route path="notifications" element={<BeneficiaryNotifications />} />
        </Route>

        <Route element={
          <ProtectedRoute allowedRoles={['case_worker', 'supervisor']}>
            <Outlet />
          </ProtectedRoute>
        }>
          <Route path="worker/dashboard" element={<CaseWorkerDashboard />} />
          <Route path="worker/cases" element={<CaseWorkerCases />} />
          <Route path="worker/cases/:id" element={<CaseWorkerCaseDetail />} />
          <Route path="worker/search" element={<CaseWorkerSearch />} />
        </Route>

        <Route element={
          <ProtectedRoute allowedRoles={['case_worker', 'supervisor', 'org_admin']}>
            <Outlet />
          </ProtectedRoute>
        }>
          <Route path="assessments" element={<Assessments />} />
          <Route path="assessments/:id" element={<AssessmentDetail />} />
        </Route>

        <Route element={
          <ProtectedRoute allowedRoles={['org_admin', 'supervisor']}>
            <Outlet />
          </ProtectedRoute>
        }>
          <Route path="admin/dashboard" element={<OrgAdminDashboard />} />
          <Route path="admin/users" element={<OrgAdminUsers />} />
          <Route path="admin/services" element={<OrgAdminServices />} />
          <Route path="admin/settings" element={<OrgAdminSettings />} />
        </Route>

        <Route element={
          <ProtectedRoute allowedRoles={['case_worker', 'supervisor', 'org_admin', 'platform_admin']}>
            <Outlet />
          </ProtectedRoute>
        }>
          <Route path="population/overview" element={<PopulationOverview />} />
          <Route path="population/locations" element={<PopulationLocations />} />
          <Route path="population/households" element={<PopulationHouseholds />} />
          <Route path="population/households/:id" element={<PopulationHouseholdDetail />} />
          <Route path="population/persons" element={<PopulationPersons />} />
          <Route path="population/persons/:id" element={<PopulationPersonDetail />} />
          <Route path="distributions" element={<PopulationDistributions />} />
        </Route>

        <Route element={
          <ProtectedRoute allowedRoles={['beneficiary', 'case_worker', 'supervisor', 'org_admin', 'platform_admin']}>
            <Outlet />
          </ProtectedRoute>
        }>
          <Route path="agent" element={<AgentChat />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

function AppShell() {
  const { i18n } = useLanguage();
  const { initializeAuth } = useAuth();

  useEffect(() => {
    document.documentElement.dir = i18n.dir;
    document.documentElement.lang = i18n.locale;
    initializeAuth();
  }, [i18n, initializeAuth]);

  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

function AppContent() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <LanguageProvider>
          <AppShell />
        </LanguageProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default AppContent;