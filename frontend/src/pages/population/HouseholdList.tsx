import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, Home, Plus, Trash2 } from 'lucide-react';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input, Select } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, LocationSelect, OrgSelect, canAdminPop } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import { POP_AGE_GROUPS } from '../../types';
import type { DemographicBucket } from '../../types';

interface MemberRow { full_name: string; date_of_birth: string; gender: string; family_relationship: string; }

export default function HouseholdList() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isAdmin = canAdminPop(user?.role);
  const [organizationId, setOrganizationId] = useState<number | undefined>(undefined);
  const [statusFilter, setStatusFilter] = useState('');
  const [error, setError] = useState<string | undefined>(undefined);
  const [showCreate, setShowCreate] = useState(false);
  const [headUserId, setHeadUserId] = useState('');
  const [locationId, setLocationId] = useState<number | null>(null);
  const [contactPhone, setContactPhone] = useState('');
  const [city, setCity] = useState('');
  const [district, setDistrict] = useState('');
  const [buckets, setBuckets] = useState<DemographicBucket[]>([]);
  const [members, setMembers] = useState<MemberRow[]>([]);

  const scoped = user?.role !== 'platform_admin' || organizationId !== undefined;
  const query = useQuery({
    queryKey: ['pop-households', organizationId, statusFilter],
    queryFn: () => api.listPopulationHouseholds({ organization_id: organizationId, status: statusFilter || undefined }),
    enabled: scoped,
  });

  const createMutation = useMutation({
    mutationFn: () => api.createPopulationHousehold({
      organization_id: organizationId,
      head_user_id: headUserId.trim() ? Number(headUserId) : null,
      initial_location_id: locationId,
      contact_phone: contactPhone.trim() || undefined,
      city: city.trim() || undefined,
      district: district.trim() || undefined,
      demographic_counts: buckets.filter((b) => b.count > 0),
      initial_members: members
        .filter((m) => m.full_name.trim())
        .map((m) => ({
          full_name: m.full_name.trim(),
          date_of_birth: m.date_of_birth ? `${m.date_of_birth}T00:00:00` : undefined,
          gender: m.gender || undefined,
          family_relationship: m.family_relationship.trim() || undefined,
        })),
    }),
    onSuccess: (hh) => {
      setError(undefined);
      queryClient.invalidateQueries({ queryKey: ['pop-households'] });
      navigate(`/population/households/${hh.id}`);
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('populationHouseholds')}</h1>
          <p className="text-secondary-500">{t('popOverviewDesc')}</p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
          <Select
            label={t('status')}
            options={[
              { value: '', label: t('allStatuses') },
              { value: 'active', label: t('active') },
            ]}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full sm:w-44"
          />
          <OrgSelect value={organizationId} onChange={setOrganizationId} />
          {isAdmin && (
            <Button onClick={() => setShowCreate((s) => !s)}>
              <Plus className="w-4 h-4" /> {t('createHousehold')}
            </Button>
          )}
        </div>
      </div>

      <ErrorBox message={error || (query.isError ? getApiErrorMessage(query.error) : undefined)} />

      {isAdmin && showCreate && (
        <Card>
          <CardHeader><CardTitle>{t('createHousehold')}</CardTitle></CardHeader>
          <CardContent>
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (headUserId.trim() && Number.isNaN(Number(headUserId))) {
                  setError(t('error'));
                  return;
                }
                createMutation.mutate();
              }}
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input label={t('registeredHead')} value={headUserId} onChange={(e) => setHeadUserId(e.target.value)} inputMode="numeric" placeholder={t('noRegisteredHead')} />
                <LocationSelect value={locationId} onChange={setLocationId} organizationId={organizationId} />
                <Input label={t('phone')} value={contactPhone} onChange={(e) => setContactPhone(e.target.value)} />
                <Input label={t('city')} value={city} onChange={(e) => setCity(e.target.value)} />
                <Input label={t('district')} value={district} onChange={(e) => setDistrict(e.target.value)} />
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <h3 className="font-medium text-secondary-900">{t('demographicCounts')}</h3>
                  <Button type="button" variant="outline" size="sm" onClick={() => setBuckets([...buckets, { age_group: '0-4', sex: 'female', count: 0 }])}>
                    <Plus className="w-3 h-3" /> {t('addRow')}
                  </Button>
                </div>
                {buckets.map((b, i) => (
                  <div key={i} className="flex gap-2 mb-2">
                    <Select
                      options={POP_AGE_GROUPS.map((g) => ({ value: g, label: g }))}
                      value={b.age_group}
                      onChange={(e) => setBuckets(buckets.map((x, j) => (j === i ? { ...x, age_group: e.target.value } : x)))}
                      className="w-32"
                    />
                    <Select
                      options={['female', 'male', 'unknown'].map((s) => ({ value: s, label: s }))}
                      value={b.sex}
                      onChange={(e) => setBuckets(buckets.map((x, j) => (j === i ? { ...x, sex: e.target.value } : x)))}
                      className="w-32"
                    />
                    <Input type="number" min={0} value={String(b.count)} onChange={(e) => setBuckets(buckets.map((x, j) => (j === i ? { ...x, count: Number(e.target.value) } : x)))} className="w-24" />
                    <Button type="button" variant="outline" size="sm" onClick={() => setBuckets(buckets.filter((_, j) => j !== i))}>
                      <Trash2 className="w-3 h-3" />
                    </Button>
                  </div>
                ))}
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <h3 className="font-medium text-secondary-900">{t('namedPeople')}</h3>
                  <Button type="button" variant="outline" size="sm" onClick={() => setMembers([...members, { full_name: '', date_of_birth: '', gender: '', family_relationship: '' }])}>
                    <Plus className="w-3 h-3" /> {t('addRow')}
                  </Button>
                </div>
                {members.map((m, i) => (
                  <div key={i} className="grid grid-cols-2 lg:grid-cols-5 gap-2 mb-2">
                    <Input label={i === 0 ? t('fullName') : undefined} value={m.full_name} onChange={(e) => setMembers(members.map((x, j) => (j === i ? { ...x, full_name: e.target.value } : x)))} />
                    <Input type="date" label={i === 0 ? t('dateOfBirth') : undefined} value={m.date_of_birth} onChange={(e) => setMembers(members.map((x, j) => (j === i ? { ...x, date_of_birth: e.target.value } : x)))} />
                    <Select label={i === 0 ? t('popGender') : undefined} options={[{ value: '', label: '—' }, { value: 'female', label: 'female' }, { value: 'male', label: 'male' }, { value: 'unknown', label: 'unknown' }]} value={m.gender} onChange={(e) => setMembers(members.map((x, j) => (j === i ? { ...x, gender: e.target.value } : x)))} />
                    <Input label={i === 0 ? t('relationship') : undefined} value={m.family_relationship} onChange={(e) => setMembers(members.map((x, j) => (j === i ? { ...x, family_relationship: e.target.value } : x)))} />
                    <Button type="button" variant="outline" size="sm" onClick={() => setMembers(members.filter((_, j) => j !== i))}>
                      <Trash2 className="w-3 h-3" />
                    </Button>
                  </div>
                ))}
              </div>

              <Button type="submit" loading={createMutation.isPending}>{t('createHousehold')}</Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        {query.isLoading ? (
          <CardContent className="py-10 flex justify-center"><LoadingSpinner size="lg" /></CardContent>
        ) : (query.data || []).length > 0 ? (
          <div className="overflow-x-auto">
            <table className="table w-full">
              <thead>
                <tr>
                  <th>{t('household')}</th>
                  <th>{t('registeredHead')}</th>
                  <th>{t('organization')}</th>
                  <th>{t('members')}</th>
                  <th>{t('status')}</th>
                  <th className="text-center">{t('actions')}</th>
                </tr>
              </thead>
              <tbody>
                {(query.data || []).map((hh) => (
                  <tr key={hh.id}>
                    <td className="font-mono font-medium">
                      <span className="flex items-center gap-1"><Home className="w-4 h-4 text-secondary-400" />{hh.household_reference}</span>
                    </td>
                    <td>{hh.primary_beneficiary_id ? `#${hh.primary_beneficiary_id}` : <span className="text-secondary-500">{t('noRegisteredHead')}</span>}</td>
                    <td>{hh.organization_id ?? '—'}</td>
                    <td>{hh.members?.length ?? 0}</td>
                    <td><Badge variant={hh.record_status === 'active' ? 'success' : 'secondary'}>{hh.record_status}</Badge></td>
                    <td className="text-center">
                      <Link to={`/population/households/${hh.id}`} className="text-primary-600 hover:text-primary-700 text-sm font-medium">
                        <Eye className="w-4 h-4 inline" /> {t('viewFamily')}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <CardContent className="text-center py-12 text-secondary-500">{t('popEmpty')}</CardContent>
        )}
      </Card>
    </div>
  );
}
