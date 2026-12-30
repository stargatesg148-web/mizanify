import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input, Select } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, canAdminPop, canApprovePop } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';

export default function PersonDetail() {
  const { id } = useParams();
  const personId = Number(id);
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = canAdminPop(user?.role);
  const canApprove = canApprovePop(user?.role);
  const [error, setError] = useState<string | undefined>(undefined);
  const [notice, setNotice] = useState<string | undefined>(undefined);
  const [form, setForm] = useState({ full_name: '', date_of_birth: '', gender: '', national_id: '', family_relationship: '', linked_user_id: '' });
  const [membershipHousehold, setMembershipHousehold] = useState('');
  const [membershipEffectiveAt, setMembershipEffectiveAt] = useState('');
  const [membershipReason, setMembershipReason] = useState('');
  const [transferTo, setTransferTo] = useState('');
  const [transferEffectiveAt, setTransferEffectiveAt] = useState('');
  const [closeEffectiveAt, setCloseEffectiveAt] = useState('');

  const person = useQuery({ queryKey: ['pop-person', personId], queryFn: () => api.getPerson(personId), enabled: Number.isFinite(personId) });
  const memberships = useQuery({ queryKey: ['pop-person-memberships', personId], queryFn: () => api.getPersonMemberships(personId), enabled: Number.isFinite(personId) });
  const households = useQuery({
    queryKey: ['pop-households-mini-pd', person.data?.organization_id],
    queryFn: () => api.listPopulationHouseholds({ organization_id: person.data?.organization_id ?? undefined }),
    enabled: !!person.data && (isAdmin || canApprove),
  });

  useEffect(() => {
    if (person.data) {
      setForm({
        full_name: person.data.full_name,
        date_of_birth: person.data.date_of_birth ? person.data.date_of_birth.slice(0, 10) : '',
        gender: person.data.gender || '',
        national_id: person.data.national_id || '',
        family_relationship: person.data.family_relationship || '',
        linked_user_id: person.data.user_id ? String(person.data.user_id) : '',
      });
    }
  }, [person.data]);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['pop-person', personId] });
    queryClient.invalidateQueries({ queryKey: ['pop-person-memberships', personId] });
    queryClient.invalidateQueries({ queryKey: ['pop-persons'] });
  };
  const onOk = (msg?: string) => { setError(undefined); if (msg) setNotice(msg); invalidate(); };
  const onErr = (e: unknown) => setError(getApiErrorMessage(e));

  const update = useMutation({
    mutationFn: () => api.updatePerson(personId, {
      full_name: form.full_name.trim(),
      date_of_birth: form.date_of_birth ? `${form.date_of_birth}T00:00:00` : null,
      gender: form.gender || null,
      national_id: form.national_id.trim() || null,
      family_relationship: form.family_relationship.trim() || null,
      linked_user_id: form.linked_user_id.trim() ? Number(form.linked_user_id) : null,
    }),
    onSuccess: () => onOk(),
    onError: onErr,
  });
  const deactivate = useMutation({
    mutationFn: () => api.deactivatePerson(personId),
    onSuccess: () => onOk(t('deactivatePerson')),
    onError: onErr,
  });
  const addMembership = useMutation({
    mutationFn: () => api.addMembership({
      person_id: personId,
      household_id: Number(membershipHousehold),
      effective_at: membershipEffectiveAt ? new Date(membershipEffectiveAt).toISOString() : undefined,
      reason: membershipReason.trim() || undefined,
    }),
    onSuccess: () => onOk(t('addMembership')),
    onError: onErr,
  });
  const transfer = useMutation({
    mutationFn: () => api.transferMembership({
      person_id: personId,
      to_household_id: Number(transferTo),
      effective_at: transferEffectiveAt ? new Date(transferEffectiveAt).toISOString() : undefined,
      reason: 'transfer',
    }),
    onSuccess: () => onOk(t('transferPerson')),
    onError: onErr,
  });
  const closeMembership = useMutation({
    mutationFn: () => api.closeMembership({
      person_id: personId,
      effective_at: closeEffectiveAt ? new Date(closeEffectiveAt).toISOString() : undefined,
      reason: 'left',
    }),
    onSuccess: () => onOk(t('closeMembership')),
    onError: onErr,
  });

  if (!Number.isFinite(personId)) return <ErrorBox message={t('error')} />;
  if (person.isLoading) return <div className="flex justify-center py-10"><LoadingSpinner size="lg" /></div>;
  const p = person.data;
  const householdOptions = [
    { value: '', label: '—' },
    ...(households.data || []).map((h) => ({ value: String(h.id), label: h.household_reference })),
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-secondary-900">{t('personDetails')}</h1>
        <p className="text-secondary-500">{p?.full_name}</p>
      </div>

      <ErrorBox message={error || (person.isError ? getApiErrorMessage(person.error) : undefined)} />
      {notice && <div className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">{notice}</div>}

      {p && (
        <Card>
          <CardContent className="p-4 grid grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
            <div><p className="text-secondary-500">{t('dateOfBirth')}</p><p className="font-medium">{p.date_of_birth ? new Date(p.date_of_birth).toLocaleDateString() : t('notProvided')}</p></div>
            <div><p className="text-secondary-500">{t('popGender')}</p><p className="font-medium">{p.gender || t('notProvided')}</p></div>
            <div><p className="text-secondary-500">{t('popNationalId')}</p><p className="font-medium font-mono">{p.national_id || t('notProvided')}</p></div>
            <div><p className="text-secondary-500">{t('relationship')}</p><p className="font-medium">{p.family_relationship || t('notProvided')}</p></div>
            <div><p className="text-secondary-500">{t('linkedAccount')}</p><p className="font-medium">{p.user_id ? `#${p.user_id}` : t('noLoginAccount')}</p></div>
            <div><p className="text-secondary-500">{t('household')}</p><p className="font-medium">{p.household_id ? <Link to={`/population/households/${p.household_id}`} className="text-primary-600 hover:text-primary-700">#{p.household_id}</Link> : t('notProvided')}</p></div>
            <div><p className="text-secondary-500">{t('organization')}</p><p className="font-medium">{p.organization_id ?? '—'}</p></div>
            <div><p className="text-secondary-500">{t('status')}</p><Badge variant={p.member_status === 'active' ? 'success' : 'secondary'}>{p.member_status}</Badge></div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader><CardTitle>{t('membershipHistory')}</CardTitle></CardHeader>
        <CardContent>
          {memberships.isLoading ? (
            <LoadingSpinner />
          ) : (memberships.data || []).length > 0 ? (
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead><tr><th>{t('household')}</th><th>{t('effectiveAt')}</th><th>{t('reason') || ''}</th></tr></thead>
                <tbody>
                  {(memberships.data || []).map((m) => (
                    <tr key={m.id}>
                      <td><Link to={`/population/households/${m.household_id}`} className="text-primary-600 hover:text-primary-700 font-medium">#{m.household_id}</Link></td>
                      <td>{new Date(m.effective_from).toLocaleString()}{m.effective_to ? ` → ${new Date(m.effective_to).toLocaleString()}` : ''}</td>
                      <td>{m.reason || t('notProvided')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-secondary-500">{t('popEmpty')}</p>
          )}
        </CardContent>
      </Card>

      {isAdmin && p && (
        <Card>
          <CardHeader><CardTitle>{t('edit')}</CardTitle></CardHeader>
          <CardContent>
            <form className="grid grid-cols-1 sm:grid-cols-2 gap-4" onSubmit={(e) => { e.preventDefault(); update.mutate(); }}>
              <Input label={t('fullName')} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
              <Input type="date" label={t('dateOfBirth')} value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} />
              <Select label={t('popGender')} options={[{ value: '', label: '—' }, { value: 'female', label: 'female' }, { value: 'male', label: 'male' }, { value: 'unknown', label: 'unknown' }]} value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })} />
              <Input label={t('popNationalId')} value={form.national_id} onChange={(e) => setForm({ ...form, national_id: e.target.value })} />
              <Input label={t('relationship')} value={form.family_relationship} onChange={(e) => setForm({ ...form, family_relationship: e.target.value })} />
              <Input label={t('linkedAccount')} value={form.linked_user_id} onChange={(e) => setForm({ ...form, linked_user_id: e.target.value })} inputMode="numeric" placeholder={t('noLoginAccount')} />
              <div className="flex gap-2 sm:col-span-2">
                <Button type="submit" loading={update.isPending}>{t('save')}</Button>
                <Button type="button" variant="outline" onClick={() => { if (window.confirm(t('deactivatePerson'))) deactivate.mutate(); }} loading={deactivate.isPending}>
                  {t('deactivatePerson')}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {(isAdmin || canApprove) && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {isAdmin && (
            <Card>
              <CardHeader><CardTitle>{t('addMembership')}</CardTitle></CardHeader>
              <CardContent>
                <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (membershipHousehold) addMembership.mutate(); }}>
                  <Select label={t('household')} options={householdOptions} value={membershipHousehold} onChange={(e) => setMembershipHousehold(e.target.value)} required />
                  <Input type="datetime-local" label={t('effectiveAt')} value={membershipEffectiveAt} onChange={(e) => setMembershipEffectiveAt(e.target.value)} />
                  <Input label={t('reason')} value={membershipReason} onChange={(e) => setMembershipReason(e.target.value)} />
                  <Button type="submit" loading={addMembership.isPending}>{t('addMembership')}</Button>
                </form>
              </CardContent>
            </Card>
          )}
          {canApprove && (
            <Card>
              <CardHeader><CardTitle>{t('transferPerson')}</CardTitle></CardHeader>
              <CardContent>
                <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (transferTo) transfer.mutate(); }}>
                  <Select label={t('toHousehold')} options={householdOptions} value={transferTo} onChange={(e) => setTransferTo(e.target.value)} required />
                  <Input type="datetime-local" label={t('effectiveAt')} value={transferEffectiveAt} onChange={(e) => setTransferEffectiveAt(e.target.value)} />
                  <Button type="submit" loading={transfer.isPending}>{t('transferPerson')}</Button>
                </form>
              </CardContent>
            </Card>
          )}
          {isAdmin && (
            <Card>
              <CardHeader><CardTitle>{t('closeMembership')}</CardTitle></CardHeader>
              <CardContent>
                <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); closeMembership.mutate(); }}>
                  <Input type="datetime-local" label={t('effectiveAt')} value={closeEffectiveAt} onChange={(e) => setCloseEffectiveAt(e.target.value)} />
                  <Button type="submit" variant="outline" loading={closeMembership.isPending}>{t('closeMembership')}</Button>
                </form>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
