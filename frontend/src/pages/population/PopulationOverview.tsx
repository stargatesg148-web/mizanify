import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { MapPin } from 'lucide-react';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, OrgSelect } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import type { PopulationByLocationRow } from '../../types';

function TotalsTable({ rows }: { rows: PopulationByLocationRow[] }) {
  const { t } = useLanguage();
  const totals = rows.reduce(
    (acc, r) => ({
      households: acc.households + (r.households || 0),
      named: acc.named + (r.named_total || 0),
      aggregate: acc.aggregate + (r.aggregate_total || 0),
      total: acc.total + (r.total || 0),
    }),
    { households: 0, named: 0, aggregate: 0, total: 0 },
  );
  const cards = [
    { label: t('populationHouseholds'), value: totals.households },
    { label: t('namedTotal'), value: totals.named },
    { label: t('aggregateTotal'), value: totals.aggregate },
    { label: t('totalPeople'), value: totals.total },
  ];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => (
          <Card key={c.label}>
            <CardContent className="p-4 text-center">
              <p className="text-2xl font-bold text-secondary-900">{c.value}</p>
              <p className="text-sm text-secondary-500">{c.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>
      {rows.length > 0 ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="table w-full">
              <thead>
                <tr>
                  <th>{t('location')}</th>
                  <th>{t('populationHouseholds')}</th>
                  <th>{t('namedTotal')}</th>
                  <th>{t('aggregateTotal')}</th>
                  <th>{t('totalPeople')}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={String(r.location_id)}>
                    <td className="font-medium">
                      <span className="flex items-center gap-1">
                        <MapPin className="w-4 h-4 text-secondary-400" />
                        {r.location_name || `#${r.location_id}`}
                      </span>
                    </td>
                    <td>{r.households}</td>
                    <td>{r.named_total}</td>
                    <td>{r.aggregate_total}</td>
                    <td className="font-semibold">{r.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <Card>
          <CardContent className="text-center py-8 text-secondary-500">{t('popEmpty')}</CardContent>
        </Card>
      )}
    </div>
  );
}

export default function PopulationOverview() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const [organizationId, setOrganizationId] = useState<number | undefined>(undefined);
  const [asOf, setAsOf] = useState('');
  const scoped = user?.role !== 'platform_admin' || organizationId !== undefined;

  const current = useQuery({
    queryKey: ['pop-by-location', organizationId],
    queryFn: () => api.getPopulationByLocation({ organization_id: organizationId }),
    enabled: scoped,
  });
  const historical = useQuery({
    queryKey: ['pop-historical', organizationId, asOf],
    queryFn: () => api.getPopulationByLocation({ organization_id: organizationId, as_of: new Date(asOf).toISOString() }),
    enabled: scoped && asOf.length > 0,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('populationOverview')}</h1>
          <p className="text-secondary-500">{t('popOverviewDesc')}</p>
        </div>
        <OrgSelect value={organizationId} onChange={setOrganizationId} />
      </div>

      <ErrorBox message={current.isError ? getApiErrorMessage(current.error) : undefined} />
      {current.isLoading ? (
        <LoadingSpinner size="lg" />
      ) : (
        scoped && <TotalsTable rows={current.data || []} />
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t('historicalView')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
            <Input
              type="datetime-local"
              label={t('asOf')}
              value={asOf}
              onChange={(e) => setAsOf(e.target.value)}
              className="w-full sm:w-72"
            />
            <Button variant="outline" onClick={() => historical.refetch()} disabled={!asOf || historical.isFetching}>
              {t('historicalView')}
            </Button>
          </div>
          <ErrorBox message={historical.isError ? getApiErrorMessage(historical.error) : undefined} />
          {historical.isFetching ? (
            <LoadingSpinner />
          ) : historical.data ? (
            <TotalsTable rows={historical.data} />
          ) : (
            <p className="text-sm text-secondary-500">{t('popEmpty')}</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
