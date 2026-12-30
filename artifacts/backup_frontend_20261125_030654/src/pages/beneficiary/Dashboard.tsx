import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FileText, PlusCircle, FolderOpen, Bell, Clock, CheckCircle, AlertCircle, XCircle, Eye, ExternalLink } from 'lucide-react';
import { api, AssistanceRequest } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

export default function BeneficiaryDashboard() {
  const { t } = useLanguage();
  
  const { data: requests, isLoading } = useQuery({
    queryKey: ['my-requests'],
    queryFn: () => api.listRequests({ page: 1, page_size: 5 }),
  });

  const stats = [
    { label: 'totalRequests', value: requests?.total || 0, icon: FileText, color: 'text-primary-600', bg: 'bg-primary-100' },
    { label: 'pendingRequests', value: requests?.items.filter(r => r.status === 'submitted' || r.status === 'under_verification').length || 0, icon: Clock, color: 'text-yellow-600', bg: 'bg-yellow-100' },
    { label: 'inProgress', value: requests?.items.filter(r => r.status === 'under_human_review' || r.status === 'in_follow_up').length || 0, icon: AlertCircle, color: 'text-blue-600', bg: 'bg-blue-100' },
    { label: 'completed', value: requests?.items.filter(r => r.status === 'closed').length || 0, icon: CheckCircle, color: 'text-green-600', bg: 'bg-green-100' },
  ];

  const recentRequests = requests?.items.slice(0, 5) || [];

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Welcome Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('welcome')}</h1>
          <p className="text-secondary-500 mt-1">{t('dashboardSubtitle')}</p>
        </div>
        <Link to="/requests/new">
          <Button>
            <PlusCircle className="w-4 h-4 mr-2" />
            {t('newRequest')}
          </Button>
        </Link>
      </div>

      {/* Stats Grid */}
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

      {/* Recent Requests */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <h2 className="text-lg font-semibold text-secondary-900">{t('recentRequests')}</h2>
        <Link to="/requests">
          <Button variant="ghost" size="sm">
            {t('viewAll')} <ExternalLink className="w-3 h-3 ml-1" />
          </Button>
        </Link>
      </div>

      {recentRequests.length > 0 ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="table w-full">
              <thead>
                <tr>
                  <th>{t('requestNumber')}</th>
                  <th>{t('serviceType')}</th>
                  <th>{t('requestDate')}</th>
                  <th>{t('status')}</th>
                  <th className="text-center">{t('actions')}</th>
                </tr>
              </thead>
              <tbody>
                {recentRequests.map((request) => (
                  <tr key={request.id}>
                    <td className="font-mono font-medium">{request.request_number}</td>
                    <td>{request.service?.name || 'N/A'}</td>
                    <td className="text-secondary-500">
                      {new Date(request.created_at).toLocaleDateString(t('locale') === 'ar' ? 'ar-SA' : 'en-US')}
                    </td>
                    <td><StatusBadge status={request.status} /></td>
                    <td className="text-center">
                      <Link to={`/requests/${request.id}`} className="text-primary-600 hover:text-primary-700 text-sm font-medium">
                        <Eye className="w-4 h-4 inline mr-1" /> {t('viewDetails')}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <Card className="text-center py-12">
          <FileText className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noRequests')}</h3>
          <p className="text-secondary-500 mb-4">{t('noRequestsDescription')}</p>
          <Link to="/requests/new">
            <Button>
              <PlusCircle className="w-4 h-4 mr-2" />
              {t('createFirstRequest')}
            </Button>
          </Link>
        </Card>
      )}

      {/* Quick Actions */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Link to="/requests/new" className="card-hover">
          <Card className="h-full text-center py-6 hover:shadow-md transition-shadow cursor-pointer">
            <CardContent>
              <PlusCircle className="w-10 h-10 mx-auto text-primary-600 mb-3" />
              <h3 className="font-medium text-secondary-900">{t('newRequest')}</h3>
              <p className="text-sm text-secondary-500 mt-1">{t('newRequestDescription')}</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/services" className="card-hover">
          <Card className="h-full text-center py-6 hover:shadow-md transition-shadow cursor-pointer">
            <CardContent>
              <FolderOpen className="w-10 h-10 mx-auto text-green-600 mb-3" />
              <h3 className="font-medium text-secondary-900">{t('services')}</h3>
              <p className="text-sm text-secondary-500 mt-1">{t('browseServices')}</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/profile" className="card-hover">
          <Card className="h-full text-center py-6 hover:shadow-md transition-shadow cursor-pointer">
            <CardContent>
              <FileText className="w-10 h-10 mx-auto text-blue-600 mb-3" />
              <h3 className="font-medium text-secondary-900">{t('profile')}</h3>
              <p className="text-sm text-secondary-500 mt-1">{t('updateProfile')}</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/notifications" className="card-hover">
          <Card className="h-full text-center py-6 hover:shadow-md transition-shadow cursor-pointer">
            <CardContent>
              <Bell className="w-10 h-10 mx-auto text-yellow-600 mb-3" />
              <h3 className="font-medium text-secondary-900">{t('notifications')}</h3>
              <p className="text-sm text-secondary-500 mt-1">{t('viewNotifications')}</p>
            </CardContent>
          </Card>
        </Link>
      </div>
    </div>
  );
}