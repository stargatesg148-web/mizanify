import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FileText, Users, Clock, AlertCircle, CheckCircle, Search, Filter, Plus } from 'lucide-react';
import { api, AssistanceRequest } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

export default function CaseWorkerDashboard() {
  const { t } = useLanguage();
  
  const { data: requests, isLoading } = useQuery({
    queryKey: ['worker-cases'],
    queryFn: () => api.listRequests({ page: 1, page_size: 5 }),
  });

  const stats = [
    { label: 'incomingCases', value: requests?.items.filter(r => r.status === 'submitted' || r.status === 'under_verification').length || 0, icon: FileText, color: 'text-blue-600', bg: 'bg-blue-100' },
    { label: 'myCases', value: requests?.items.filter(r => r.assigned_worker_id).length || 0, icon: Users, color: 'text-primary-600', bg: 'bg-primary-100' },
    { label: 'pendingReview', value: requests?.items.filter(r => r.status === 'under_human_review').length || 0, icon: Clock, color: 'text-yellow-600', bg: 'bg-yellow-100' },
    { label: 'completed', value: requests?.items.filter(r => r.status === 'closed').length || 0, icon: CheckCircle, color: 'text-green-600', bg: 'bg-green-100' },
  ];

  const recentRequests = requests?.items.slice(0, 5) || [];

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('workerDashboard')}</h1>
          <p className="text-secondary-500 mt-1">{t('workerDashboardDescription')}</p>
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

      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <h2 className="text-lg font-semibold text-secondary-900">{t('recentCases')}</h2>
        <Link to="/worker/cases">
          <Button variant="ghost" size="sm">
            {t('viewAll')}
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
                  <th>{t('beneficiary')}</th>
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
                    <td>{request.beneficiary?.full_name || 'N/A'}</td>
                    <td>{request.service?.name || 'N/A'}</td>
                    <td className="text-secondary-500">
                      {new Date(request.created_at).toLocaleDateString()}
                    </td>
                    <td><StatusBadge status={request.status} /></td>
                    <td className="text-center">
                      <Link to={`/worker/cases/${request.id}`} className="text-primary-600 hover:text-primary-700 text-sm font-medium">
                        {t('review')}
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
          <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noCases')}</h3>
          <p className="text-secondary-500">{t('noCasesDescription')}</p>
        </Card>
      )}
    </div>
  );
}