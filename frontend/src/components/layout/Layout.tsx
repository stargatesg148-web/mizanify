import { useState } from 'react';
import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Menu, X, LogOut, User, Settings, ChevronRight, Bell, Globe, LayoutDashboard, Users, FileText, Search, FolderOpen, PlusCircle, Home, ClipboardList, MessageSquare, MapPin, Navigation, Package } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import { Button } from '../ui/Button';
import { clsx } from 'clsx';

const navigation = {
  beneficiary: [
    { name: 'dashboard', href: '/dashboard', icon: LayoutDashboard, roles: ['beneficiary'] },
    { name: 'myRequests', href: '/requests', icon: FileText, roles: ['beneficiary'] },
    { name: 'newRequest', href: '/requests/new', icon: PlusCircle, roles: ['beneficiary'] },
    { name: 'services', href: '/services', icon: FolderOpen, roles: ['beneficiary'] },
    { name: 'profile', href: '/profile', icon: User, roles: ['beneficiary'] },
    { name: 'household', href: '/household', icon: Home, roles: ['beneficiary'] },
    { name: 'family', href: '/family', icon: Users, roles: ['beneficiary'] },
    { name: 'notifications', href: '/notifications', icon: Bell, roles: ['beneficiary'] },
    { name: 'agent', href: '/agent', icon: MessageSquare, roles: ['beneficiary', 'case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
  ],
  case_worker: [
    { name: 'dashboard', href: '/worker/dashboard', icon: LayoutDashboard, roles: ['case_worker', 'supervisor'] },
    { name: 'cases', href: '/worker/cases', icon: FileText, roles: ['case_worker', 'supervisor'] },
    { name: 'search', href: '/worker/search', icon: Search, roles: ['case_worker', 'supervisor'] },
    { name: 'assessments', href: '/assessments', icon: ClipboardList, roles: ['case_worker', 'supervisor', 'org_admin'] },
    { name: 'populationOverview', href: '/population/overview', icon: MapPin, roles: ['case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
    { name: 'populationLocations', href: '/population/locations', icon: Navigation, roles: ['case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
    { name: 'populationHouseholds', href: '/population/households', icon: Home, roles: ['case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
    { name: 'persons', href: '/population/persons', icon: Users, roles: ['case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
    { name: 'aidDistributions', href: '/distributions', icon: Package, roles: ['case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
    { name: 'agent', href: '/agent', icon: MessageSquare, roles: ['case_worker', 'supervisor', 'org_admin', 'platform_admin'] },
  ],
  org_admin: [
    { name: 'dashboard', href: '/admin/dashboard', icon: LayoutDashboard, roles: ['org_admin', 'supervisor'] },
    { name: 'users', href: '/admin/users', icon: Users, roles: ['org_admin', 'supervisor'] },
    { name: 'services', href: '/admin/services', icon: FolderOpen, roles: ['org_admin', 'supervisor'] },
    { name: 'settings', href: '/admin/settings', icon: Settings, roles: ['org_admin', 'supervisor'] },
    { name: 'agent', href: '/agent', icon: MessageSquare, roles: ['org_admin', 'supervisor', 'platform_admin'] },
  ],
};

function getNavigationForRole(role: string) {
  const allNav = [
    ...navigation.beneficiary,
    ...navigation.case_worker,
    ...navigation.org_admin,
  ];
  return allNav.filter(item => item.roles.includes(role));
}

export default function Layout() {
  const { user, logout } = useAuth();
  const { locale, setLanguage, t, i18n } = useLanguage();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const userNavItems = getNavigationForRole(user?.role || '');

  const { data: notifications } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => api.listNotifications(),
    enabled: !!user,
    refetchInterval: 60000,
  });
  const unreadCount = notifications?.filter(n => !n.is_read).length || 0;

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const toggleLanguage = () => {
    setLanguage(locale === 'ar' ? 'en' : 'ar');
  };

  return (
    <div className="min-h-screen bg-secondary-50">
      {/* Mobile sidebar overlay */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={clsx(
          'fixed top-0 left-0 z-50 h-screen bg-white border-r border-secondary-200 transition-transform duration-300 lg:translate-x-0',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full',
          'w-64'
        )}
        aria-label="Main navigation"
      >
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div className="flex items-center justify-between h-16 px-4 border-b border-secondary-200">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-primary-600 flex items-center justify-center">
                <span className="text-white font-bold text-lg">M</span>
              </div>
              <span className="font-semibold text-secondary-900 text-lg">MIZANIFY</span>
            </div>
            <button
              className="lg:hidden p-2 rounded-lg hover:bg-secondary-100"
              onClick={() => setMobileMenuOpen(false)}
              aria-label="Close menu"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Navigation">
            {userNavItems.map((item) => {
              const isActive = location.pathname === item.href || 
                (item.href !== '/dashboard' && location.pathname.startsWith(item.href));
              const Icon = item.icon;
              
              return (
                <NavLink
                  key={item.name}
                  to={item.href}
                  className={clsx(
                    'sidebar-link',
                    isActive && 'sidebar-link-active'
                  )}
                  onClick={() => setMobileMenuOpen(false)}
                  aria-current={isActive ? 'page' : undefined}
                >
                  <Icon className="w-5 h-5 flex-shrink-0" aria-hidden="true" />
                  <span>{t(item.name)}</span>
                </NavLink>
              );
            })}
          </nav>

          {/* User menu */}
          <div className="p-4 border-t border-secondary-200">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-full bg-primary-100 flex items-center justify-center">
                <User className="w-5 h-5 text-primary-600" aria-hidden="true" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-secondary-900 truncate">{user?.full_name}</p>
                <p className="text-xs text-secondary-500 capitalize">{user?.role.replace('_', ' ')}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                className="flex-1 justify-start"
                onClick={toggleLanguage}
              >
                <Globe className="w-4 h-4 mr-2" aria-hidden="true" />
                {locale === 'ar' ? 'English' : 'العربية'}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="flex-1 justify-start text-red-600 hover:bg-red-50"
                onClick={handleLogout}
              >
                <LogOut className="w-4 h-4 mr-2" aria-hidden="true" />
                {t('logout')}
              </Button>
            </div>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <div className="lg:pl-64">
        {/* Top bar */}
        <header className="sticky top-0 z-30 bg-white border-b border-secondary-200">
          <div className="flex items-center justify-between h-16 px-4 sm:px-6">
            <div className="flex items-center gap-4">
              <button
                className="lg:hidden p-2 rounded-lg hover:bg-secondary-100"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open menu"
              >
                <Menu className="w-6 h-6" />
              </button>
              
              {/* Breadcrumbs */}
              <nav className="hidden sm:flex items-center gap-2 text-sm" aria-label="Breadcrumb">
                <NavLink to="/" className="text-secondary-500 hover:text-secondary-700">
                  <Home className="w-4 h-4" aria-hidden="true" />
                </NavLink>
                {location.pathname !== '/' && (
                  <>
                    <ChevronRight className="w-4 h-4 text-secondary-400" aria-hidden="true" />
                    <span className="text-secondary-900 capitalize">{location.pathname.split('/').pop()?.replace('-', ' ')}</span>
                  </>
                )}
              </nav>
            </div>

            <div className="flex items-center gap-4">
              {/* Notifications */}
              <button className="relative p-2 rounded-lg hover:bg-secondary-100" aria-label="Notifications" onClick={() => navigate('/notifications')}>
                <Bell className="w-5 h-5 text-secondary-600" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 w-2 h-2 bg-red-500 rounded-full" aria-hidden="true" />
                )}
              </button>

              {/* Language toggle */}
              <Button
                variant="ghost"
                size="sm"
                onClick={toggleLanguage}
                className="hidden sm:flex"
              >
                <Globe className="w-4 h-4 mr-1" aria-hidden="true" />
                {locale === 'ar' ? 'EN' : 'عربي'}
              </Button>
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="p-4 sm:p-6 lg:p-8" dir={i18n.dir}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}