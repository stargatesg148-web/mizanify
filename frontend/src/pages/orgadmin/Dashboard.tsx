import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Users, FolderOpen, Settings, UserPlus, TrendingUp, Clock, Building2, User } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

export default function OrgAdminDashboard() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const orgId = user?.organization_id ?? 1;

  const { data } = useQuery({
    queryKey: ['org-dashboard'],
    queryFn: async () => {
      const [users, services, org] = await Promise.all([
        api.listUsers({ page_size: 5 }),
        api.listServices({ is_active: true }),
        api.getOrganization(orgId), // TODO: get actual org ID
      ]);
      return { users, services, org };
    },
  });

  const usersData = data?.users;
  const servicesData = data?.services;

  const stats = [
    { label: 'totalUsers', value: usersData?.total || 0, icon: Users, color: 'text-primary-600', bg: 'bg-primary-100' },
    { label: 'activeServices', value: servicesData?.items.filter(s => s.is_active).length || 0, icon: FolderOpen, color: 'text-green-600', bg: 'bg-green-100' },
    { label: 'pendingRequests', value: 0, icon: Clock, color: 'text-yellow-600', bg: 'bg-yellow-100' }, // Would need requests API
    { label: 'organization', value: 1, icon: Building2, color: 'text-blue-600', bg: 'bg-blue-100' },
  ];

  const recentUsers = usersData?.items.slice(0, 5) || [];

  if (usersData === undefined || servicesData === undefined) {
    return <LoadingSpinner size="lg" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('adminDashboard')}</h1>
          <p className="text-secondary-500 mt-1">{t('adminDashboardDescription')}</p>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <Card key={stat.label} className="hover:shadow-md transition-shadow">
              <CardContent className="p-6">
                <div className="flex items-center gap-4">
                  <div className={clsx('w-12 h-12 rounded-xl flex items-center justify-center', stat.bg)}>
                    <Icon className={clsx('w-6 h-6', stat.color)} />
                  </div>
                  <div>
                    <p className="text-2xl font-bold text-secondary-900">{stat.value}</p>
                    <p className="text-sm text-secondary-500">{t(stat.label)}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Recent Users */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>{t('recentUsers')}</CardTitle>
            <Link to="/admin/users">
              <Button variant="ghost" size="sm">{t('viewAll')}</Button>
            </Link>
          </CardHeader>
          <CardContent>
            {recentUsers.length > 0 ? (
              <div className="space-y-3">
                {recentUsers.map((user) => (
                  <div key={user.id} className="flex items-center justify-between p-3 bg-secondary-50 rounded-lg">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-full bg-primary-100 flex items-center justify-center">
                        <User className="w-5 h-5 text-primary-600" />
                      </div>
                      <div>
                        <p className="font-medium text-secondary-900">{user.full_name}</p>
                        <p className="text-sm text-secondary-500">{user.email}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="secondary" size="sm">{t(user.role)}</Badge>
                      <Badge variant={user.is_active ? 'success' : 'secondary'} size="sm">
                        {user.is_active ? t('active') : t('inactive')}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-center text-secondary-500 py-8">{t('noUsers')}</p>
            )}
          </CardContent>
        </Card>

        {/* Quick Actions */}
        <Card>
          <CardHeader>
            <CardTitle>{t('quickActions')}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-3">
              <Link to="/admin/users">
                <Button variant="outline" className="h-24 flex flex-col items-center gap-2">
                  <UserPlus className="w-6 h-6" />
                  <span>{t('addUser')}</span>
                </Button>
              </Link>
              <Link to="/admin/services">
                <Button variant="outline" className="h-24 flex flex-col items-center gap-2">
                  <FolderOpen className="w-6 h-6" />
                  <span>{t('manageServices')}</span>
                </Button>
              </Link>
              <Link to="/admin/settings">
                <Button variant="outline" className="h-24 flex flex-col items-center gap-2">
                  <Settings className="w-6 h-6" />
                  <span>{t('organizationSettings')}</span>
                </Button>
              </Link>
              <Link to="/worker/cases">
                <Button variant="outline" className="h-24 flex flex-col items-center gap-2">
                  <TrendingUp className="w-6 h-6" />
                  <span>{t('viewCases')}</span>
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}