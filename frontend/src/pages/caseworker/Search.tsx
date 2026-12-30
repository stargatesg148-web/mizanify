import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search, ChevronDown, Eye, User, Flag } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Select } from '../../components/ui/Input';
import { StatusBadge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';

const STATUS_OPTIONS = [
  { value: '', label: 'allStatuses' },
  { value: 'draft', label: 'draft' },
  { value: 'submitted', label: 'submitted' },
  { value: 'under_verification', label: 'underVerification' },
  { value: 'additional_info_required', label: 'additionalInfoRequired' },
  { value: 'under_human_review', label: 'underHumanReview' },
  { value: 'in_follow_up', label: 'inFollowUp' },
  { value: 'closed', label: 'closed' },
  { value: 'cancelled', label: 'cancelled' },
];

export default function CaseWorkerSearch() {
  const { t } = useLanguage();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [serviceFilter, setServiceFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const { data: requests, isLoading, refetch } = useQuery({
    queryKey: ['worker-search', page, statusFilter, searchQuery, serviceFilter, dateFrom, dateTo],
    queryFn: () => api.listRequests({ 
      page, 
      page_size: 20, 
      status: statusFilter || undefined,
      search: searchQuery || undefined,
      service_id: serviceFilter ? Number(serviceFilter) : undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }),
    placeholderData: (previousData) => previousData,
  });

  const { data: services } = useQuery({
    queryKey: ['services'],
    queryFn: () => api.listServices({ is_active: true }),
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    refetch();
  };

  const allRequests = requests?.items || [];
  const totalPages = requests?.total_pages || 1;

  if (isLoading && !requests) {
    return <LoadingSpinner size="lg" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('searchCases')}</h1>
          <p className="text-secondary-500">{t('searchDescription')}</p>
        </div>
      </div>

      {/* Search Filters */}
      <Card>
        <CardContent className="p-4">
          <form onSubmit={handleSearch} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="md:col-span-2">
                <Input
                  placeholder={t('searchByNumberBeneficiary')}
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
              />
              <Select
                label={t('filterByService')}
                options={[
                  { value: '', label: t('allServices') },
                  ...(services?.items.map(s => ({ value: s.id.toString(), label: s.name })) || []),
                ]}
                value={serviceFilter}
                onChange={(e) => { setServiceFilter(e.target.value); setPage(1); refetch(); }}
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <Input
                label={t('dateFrom')}
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />
              <Input
                label={t('dateTo')}
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
              />
              <div className="flex items-end">
                <Button type="submit" className="w-full">
                  <Search className="w-4 h-4 mr-2" />
                  {t('search')}
                </Button>
              </div>
              <div className="flex items-end">
                <Button type="button" variant="outline" className="w-full" onClick={() => { setSearchQuery(''); setStatusFilter(''); setServiceFilter(''); setDateFrom(''); setDateTo(''); setPage(1); refetch(); }}>
                  {t('clearFilters')}
                </Button>
              </div>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Results */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center justify-between">
            {t('results', { count: requests?.total || 0 })}
          </CardTitle>
        </CardHeader>
        <CardContent>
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
                            {t('view')}
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              {totalPages > 1 && (
                <div className="mt-4 flex items-center justify-between">
                  <p className="text-sm text-secondary-500">
                    {t('showing', { 
                      start: (page - 1) * 20 + 1, 
                      end: Math.min(page * 20, requests?.total || 0),
                      total: requests?.total || 0
                    })}
                  </p>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" onClick={() => setPage((p: number) => Math.max(1, p - 1))} disabled={page === 1}>
                      <ChevronDown className="w-4 h-4 rotate-180" />
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setPage((p: number) => Math.min(totalPages, p + 1))} disabled={page === totalPages}>
                      <ChevronDown className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="text-center py-12">
              <Search className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
              <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noResults')}</h3>
              <p className="text-secondary-500">{t('noResultsDescription')}</p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}