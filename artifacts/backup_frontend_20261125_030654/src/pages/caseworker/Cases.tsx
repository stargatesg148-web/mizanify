import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FileText, Search, Filter, ChevronDown, Eye, User, Clock, MoreVertical, Flag } from 'lucide-react';
import { api, AssistanceRequest } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Input';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

const STATUS_OPTIONS = [
  { value: '', label: 'allStatuses' },
  { value: 'submitted', label: 'submitted' },
  { value: 'under_verification', label: 'underVerification' },
  { value: 'additional_info_required', label: 'additionalInfoRequired' },
  { value: 'under_human_review', label: 'underHumanReview' },
  { value: 'in_follow_up', label: 'inFollowUp' },
  { value: 'closed', label: 'closed' },
  { value: 'cancelled', label: 'cancelled' },
];

export default function CaseWorkerCases() {
  const { t } = useLanguage();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [assignedFilter, setAssignedFilter] = useState<'all' | 'mine' | 'unassigned'>('all');

  const { data: requests, isLoading, refetch } = useQuery({
    queryKey: ['worker-cases', page, statusFilter, searchQuery, assignedFilter],
    queryFn: () => api.listRequests({ page, page_size: 15, status: statusFilter || undefined }),
    placeholderData: (previousData) => previousData,
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    refetch();
  };

  let allRequests = requests?.items || [];
  
  if (assignedFilter === 'mine') {
    allRequests = allRequests.filter(r => r.assigned_worker_id);
  } else if (assignedFilter === 'unassigned') {
    allRequests = allRequests.filter(r => !r.assigned_worker_id);
  }

  const totalPages = requests?.total_pages || 1;

  if (isLoading && !requests) {
    return <LoadingSpinner size="lg" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('cases')}</h1>
          <p className="text-secondary-500">{t('casesDescription')}</p>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-4">
            <div className="flex-1">
              <Input
                placeholder={t('searchCases')}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                leftIcon={<Search className="w-5 h-5 text-secondary-400" />}
              />
            </div>
            <Select
              label={t('filterByStatus')}
              options={STATUS_OPTIONS}
              value={statusFilter}
              onChange={(e) => { setStatusFilter(e.target.value); setPage(1); refetch(); }}
              className="w-full sm:w-48"
            />
            <Select
              label={t('assignmentFilter')}
              options={[
                { value: 'all', label: t('allCases') },
                { value: 'mine', label: t('myCases') },
                { value: 'unassigned', label: t('unassignedCases') },
              ]}
              value={assignedFilter}
              onChange={(e) => { setAssignedFilter(e.target.value as any); setPage(1); refetch(); }}
              className="w-full sm:w-48"
            />
          </form>
        </CardContent>
      </Card>

      {/* Cases Table */}
      <Card>
        {allRequests.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead>
                  <tr>
                    <th>{t('requestNumber')}</th>
                    <th>{t('beneficiary')}</th>
                    <th>{t('serviceType')}</th>
                    <th>{t('requestDate')}</th>
                    <th>{t('status')}</th>
                    <th>{t('assignedTo')}</th>
                    <th className="text-center">{t('actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {allRequests.map((request) => (
                    <tr key={request.id}>
                      <td className="font-mono font-medium">{request.request_number}</td>
                      <td>
                        <div>
                          <p className="font-medium">{request.beneficiary?.full_name || 'N/A'}</p>
                          <p className="text-sm text-secondary-500">{request.beneficiary?.email}</p>
                        </div>
                      </td>
                      <td>{request.service?.name || 'N/A'}</td>
                      <td className="text-secondary-500">
                        {new Date(request.created_at).toLocaleDateString()}
                      </td>
                      <td><StatusBadge status={request.status} /></td>
                      <td>
                        {request.assigned_worker ? (
                          <span className="flex items-center gap-1 text-green-600">
                            <User className="w-3 h-3" />
                            {request.assigned_worker.full_name}
                          </span>
                        ) : (
                          <span className="text-red-600 flex items-center gap-1">
                            <Flag className="w-3 h-3" />
                            {t('unassigned')}
                          </span>
                        )}
                      </td>
                      <td className="text-center">
                        <Link to={`/worker/cases/${request.id}`} className="text-primary-600 hover:text-primary-700 text-sm font-medium">
                          <Eye className="w-4 h-4 inline mr-1" />
                          {t('review')}
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <CardContent className="p-4 border-t border-secondary-200">
                <div className="flex items-center justify-between">
                  <p className="text-sm text-secondary-500">
                    {t('showing', { 
                      start: (page - 1) * 15 + 1, 
                      end: Math.min(page * 15, requests?.total || 0),
                      total: requests?.total || 0
                    })}
                  </p>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}>
                      <ChevronDown className="w-4 h-4 rotate-180" />
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages}>
                      <ChevronDown className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            )}
          </>
        ) : (
          <CardContent className="text-center py-12">
            <FileText className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
            <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noCasesFound')}</h3>
            <p className="text-secondary-500">{t('noCasesDescription')}</p>
          </CardContent>
        )}
      </Card>
    </div>
  );
}