import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Plus, Search, UserRound } from 'lucide-react';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input, Select } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, OrgSelect, canAdminPop } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';

export default function PersonList() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = canAdminPop(user?.role);
  const [organizationId, setOrganizationId] = useState<number | undefined>(undefined);
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [householdFilter, setHouseholdFilter] = useState('');
  const [error, setError] = useState<string | undefined>(undefined);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    full_name: '', date_of_birth: '', gender: '', national_id: '', family_relationship: '',
    household_id: '', linked_user_id: '', effective_at: '',
  });

  const scoped = user?.role !== 'platform_admin' || organizationId !== undefined;
  const query = useQuery({
    queryKey: ['pop-persons', organizationId, search, householdFilter],
    queryFn: () => api.listPersons({
      organization_id: organizationId,
      household_id: householdFilter.trim() ? Number(householdFilter) : undefined,
      search: search.trim() || undefined,
    }),
    enabled: scoped,
  });
  const households = useQuery({
    queryKey: ['pop-households-mini', organizationId],
    queryFn: () => api.listPopulationHouseholds({ organization_id: organizationId }),
    enabled: scoped && isAdmin,
  });

  const register = useMutation({
    mutationFn: () => api.registerPerson({
      organization_id: organizationId,
      household_id: form.household_id.trim() ? Number(form.household_id) : null,
      linked_user_id: form.linked_user_id.trim() ? Number(form.linked_user_id) : null,
      effective_at: form.effective_at ? new Date(form.effective_at).toISOString() : undefined,
      full_name: form.full_name.trim(),
      date_of_birth: form.date_of_birth ? `${form.date_of_birth}T00:00:00` : null,
      gender: form.gender || null,
      national_id: form.national_id.trim() || null,
      family_relationship: form.family_relationship.trim() || null,
    }),
    onSuccess: () => {
      setError(undefined);
      setShowCreate(false);
      setForm({ full_name: '', date_of_birth: '', gender: '', national_id: '', family_relationship: '', household_id: '', linked_user_id: '', effective_at: '' });
      queryClient.invalidateQueries({ queryKey: ['pop-persons'] });
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('persons')}</h1>
          <p className="text-secondary-500">{t('popOverviewDesc')}</p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
          <OrgSelect value={organizationId} onChange={setOrganizationId} />
          {isAdmin && (
            <Button onClick={() => setShowCreate((s) => !s)}>
              <Plus className="w-4 h-4" /> {t('registerPerson')}
            </Button>
          )}
        </div>
      </div>

      <Card>
        <CardContent className="p-4">
          <form
            className="flex flex-col sm:flex-row gap-4"
            onSubmit={(e) => { e.preventDefault(); setSearch(searchInput); }}
          >
            <div className="flex-1">
              <Input placeholder={t('search')} value={searchInput} onChange={(e) => setSearchInput(e.target.value)} leftIcon={<Search className="w-5 h-5 text-secondary-400" />} />
            </div>
            <Input label={t('household')} value={householdFilter} onChange={(e) => setHouseholdFilter(e.target.value)} inputMode="numeric" className="w-full sm:w-48" />
            <Button type="submit" variant="outline">{t('search')}</Button>
          </form>
        </CardContent>
      </Card>

      <ErrorBox message={error || (query.isError ? getApiErrorMessage(query.error) : undefined)} />

      {isAdmin && showCreate && (
        <Card>
          <CardHeader><CardTitle>{t('registerPerson')}</CardTitle></CardHeader>
          <CardContent>
            <form
              className="grid grid-cols-1 sm:grid-cols-2 gap-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!form.full_name.trim()) { setError(t('error')); return; }
                register.mutate();
              }}
            >
              <Input label={t('fullName')} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
              <Input type="date" label={t('dateOfBirth')} value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} />
              <Select label={t('popGender')} options={[{ value: '', label: '—' }, { value: 'female', label: 'female' }, { value: 'male', label: 'male' }, { value: 'unknown', label: 'unknown' }]} value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })} />
              <Input label={t('popNationalId')} value={form.national_id} onChange={(e) => setForm({ ...form, national_id: e.target.value })} />
              <Input label={t('relationship')} value={form.family_relationship} onChange={(e) => setForm({ ...form, family_relationship: e.target.value })} />
              <Select
                label={t('household')}
                options={[
                  { value: '', label: t('noLoginAccount') === t('household') ? '—' : '—' },
                  ...(households.data || []).map((h) => ({ value: String(h.id), label: h.household_reference })),
                ]}
                value={form.household_id}
                onChange={(e) => setForm({ ...form, household_id: e.target.value })}
              />
              <Input label={t('linkedAccount')} value={form.linked_user_id} onChange={(e) => setForm({ ...form, linked_user_id: e.target.value })} inputMode="numeric" placeholder={t('noLoginAccount')} />
              <Input type="datetime-local" label={t('effectiveAt')} value={form.effective_at} onChange={(e) => setForm({ ...form, effective_at: e.target.value })} />
              <div className="sm:col-span-2">
                <Button type="submit" loading={register.isPending}>{t('registerPerson')}</Button>
              </div>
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
                  <th>{t('fullName')}</th>
                  <th>{t('dateOfBirth')}</th>
                  <th>{t('popGender')}</th>
                  <th>{t('popNationalId')}</th>
                  <th>{t('household')}</th>
                  <th>{t('linkedAccount')}</th>
                  <th>{t('status')}</th>
                </tr>
              </thead>
              <tbody>
                {(query.data || []).map((p) => (
                  <tr key={p.id}>
                    <td>
                      <Link to={`/population/persons/${p.id}`} className="text-primary-600 hover:text-primary-700 font-medium">
                        <span className="flex items-center gap-1"><UserRound className="w-4 h-4 text-secondary-400" />{p.full_name}</span>
                      </Link>
                    </td>
                    <td>{p.date_of_birth ? new Date(p.date_of_birth).toLocaleDateString() : t('notProvided')}</td>
                    <td>{p.gender || t('notProvided')}</td>
                    <td className="font-mono">{p.national_id || t('notProvided')}</td>
                    <td>
                      {p.household_id ? (
                        <Link to={`/population/households/${p.household_id}`} className="text-primary-600 hover:text-primary-700">#{p.household_id}</Link>
                      ) : (
                        t('notProvided')
                      )}
                    </td>
                    <td>{p.user_id ? <Badge variant="secondary">#{p.user_id}</Badge> : <span className="text-secondary-500">{t('noLoginAccount')}</span>}</td>
                    <td><Badge variant={p.member_status === 'active' ? 'success' : 'secondary'}>{p.member_status}</Badge></td>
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
