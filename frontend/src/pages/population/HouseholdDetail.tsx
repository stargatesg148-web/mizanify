import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input, Select } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, LocationSelect, canAdminPop, canApprovePop, canRecordOps } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import { POP_AGE_GROUPS } from '../../types';
import type { DemographicBucket, SplitRequest } from '../../types';

export default function HouseholdDetail() {
  const { id } = useParams();
  const householdId = Number(id);
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = canAdminPop(user?.role);
  const canApprove = canApprovePop(user?.role);
  const canOps = canRecordOps(user?.role);
  const [error, setError] = useState<string | undefined>(undefined);
  const [notice, setNotice] = useState<string | undefined>(undefined);

  const household = useQuery({ queryKey: ['pop-household', householdId], queryFn: () => api.getHousehold(householdId), enabled: Number.isFinite(householdId) });
  const breakdown = useQuery({ queryKey: ['pop-breakdown', householdId], queryFn: () => api.getHouseholdBreakdown(householdId), enabled: Number.isFinite(householdId) });
  const counts = useQuery({ queryKey: ['pop-counts', householdId], queryFn: () => api.getDemographicCounts(householdId), enabled: Number.isFinite(householdId) });
  const movements = useQuery({ queryKey: ['pop-movements', householdId], queryFn: () => api.listMovements(householdId), enabled: Number.isFinite(householdId) });

  // Demographic counts editor (aggregate-only people; named people unaffected)
  const [buckets, setBuckets] = useState<DemographicBucket[]>([]);
  const [countsEffectiveAt, setCountsEffectiveAt] = useState('');
  useEffect(() => {
    if (counts.data) {
      const current = counts.data.filter((c) => c.effective_to === null);
      setBuckets(current.map((c) => ({ age_group: c.age_group, sex: c.sex, count: c.count })));
    }
  }, [counts.data]);
  const saveCounts = useMutation({
    mutationFn: () => api.setDemographicCounts(householdId, new Date(countsEffectiveAt).toISOString(), buckets.filter((b) => b.count > 0)),
    onSuccess: () => {
      setError(undefined);
      queryClient.invalidateQueries({ queryKey: ['pop-counts', householdId] });
      queryClient.invalidateQueries({ queryKey: ['pop-breakdown', householdId] });
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  // Record movement (operational staff)
  const [moveLocationId, setMoveLocationId] = useState<number | null>(null);
  const [moveEffectiveAt, setMoveEffectiveAt] = useState('');
  const [moveReason, setMoveReason] = useState('');
  const recordMove = useMutation({
    mutationFn: () => api.recordMovement(householdId, {
      location_id: moveLocationId as number,
      effective_at: new Date(moveEffectiveAt).toISOString(),
      reason: moveReason.trim() || undefined,
    }),
    onSuccess: () => {
      setError(undefined);
      setNotice(t('recordMovement'));
      queryClient.invalidateQueries({ queryKey: ['pop-movements', householdId] });
      queryClient.invalidateQueries({ queryKey: ['pop-breakdown', householdId] });
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  // Split request + review
  const [splitMemberIds, setSplitMemberIds] = useState<number[]>([]);
  const [splitBuckets, setSplitBuckets] = useState<DemographicBucket[]>([]);
  const [splitHead, setSplitHead] = useState('');
  const [splitDestLocation, setSplitDestLocation] = useState<number | null>(null);
  const [splitEffectiveAt, setSplitEffectiveAt] = useState('');
  const [splitReason, setSplitReason] = useState('');
  const [splitIdInput, setSplitIdInput] = useState('');
  const [splitData, setSplitData] = useState<SplitRequest | undefined>(undefined);
  const [rejectReason, setRejectReason] = useState('');
  const requestSplit = useMutation({
    mutationFn: () => api.requestSplit(householdId, {
      effective_at: new Date(splitEffectiveAt).toISOString(),
      member_ids: splitMemberIds,
      aggregate_allocations: splitBuckets.filter((b) => b.count > 0),
      proposed_head_user_id: splitHead.trim() ? Number(splitHead) : null,
      destination_location_id: splitDestLocation,
      reason: splitReason.trim() || undefined,
    }),
    onSuccess: (s) => {
      setError(undefined);
      setSplitIdInput(String(s.id));
      setSplitData(s);
      setNotice(`${t('splitRequestId')}: ${s.id} (${s.status})`);
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });
  const loadSplit = useMutation({
    mutationFn: () => api.getSplitRequest(Number(splitIdInput)),
    onSuccess: (s) => { setError(undefined); setSplitData(s); },
    onError: (e) => setError(getApiErrorMessage(e)),
  });
  const approveSplit = useMutation({
    mutationFn: () => api.approveSplit(Number(splitIdInput)),
    onSuccess: (hh) => {
      setError(undefined);
      setNotice(`${t('approveSplit')}: ${hh.household_reference}`);
      queryClient.invalidateQueries({ queryKey: ['pop-household', householdId] });
      queryClient.invalidateQueries({ queryKey: ['pop-breakdown', householdId] });
      queryClient.invalidateQueries({ queryKey: ['pop-households'] });
      loadSplit.mutate();
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });
  const rejectSplitMut = useMutation({
    mutationFn: () => api.rejectSplit(Number(splitIdInput), rejectReason.trim()),
    onSuccess: (s) => { setError(undefined); setSplitData(s); },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  const toggleMember = (mid: number, checked: boolean) =>
    setSplitMemberIds((prev) => (checked ? [...prev, mid] : prev.filter((x) => x !== mid)));

  if (!Number.isFinite(householdId)) {
    return <ErrorBox message={t('error')} />;
  }
  if (household.isLoading || breakdown.isLoading) {
    return <div className="flex justify-center py-10"><LoadingSpinner size="lg" /></div>;
  }
  const hh = household.data;
  const bd = breakdown.data;
  const members = hh?.members || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-secondary-900">{t('householdDetails')}</h1>
        <p className="text-secondary-500 font-mono">{hh?.household_reference}</p>
      </div>

      <ErrorBox message={error || (household.isError ? getApiErrorMessage(household.error) : undefined) || (breakdown.isError ? getApiErrorMessage(breakdown.error) : undefined)} />
      {notice && (
        <div className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">{notice}</div>
      )}

      {hh && (
        <Card>
          <CardContent className="p-4 grid grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-secondary-500">{t('registeredHead')}</p>
              <p className="font-medium">{hh.primary_beneficiary_id ? `#${hh.primary_beneficiary_id}` : t('noRegisteredHead')}</p>
            </div>
            <div>
              <p className="text-secondary-500">{t('organization')}</p>
              <p className="font-medium">{hh.organization_id ?? '—'}</p>
            </div>
            <div>
              <p className="text-secondary-500">{t('status')}</p>
              <Badge variant={hh.record_status === 'active' ? 'success' : 'secondary'}>{hh.record_status}</Badge>
            </div>
            <div>
              <p className="text-secondary-500">{t('location')}</p>
              <p className="font-medium">{[hh.district, hh.city].filter(Boolean).join(', ') || t('notProvided')}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {bd && (
        <Card>
          <CardHeader><CardTitle>{t('breakdown')}</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 text-center">
              <div><p className="text-xl font-bold">{bd.named_head}</p><p className="text-sm text-secondary-500">{t('registeredHead')}</p></div>
              <div><p className="text-xl font-bold">{bd.named_members}</p><p className="text-sm text-secondary-500">{t('namedPeople')}</p></div>
              <div><p className="text-xl font-bold">{bd.named_total}</p><p className="text-sm text-secondary-500">{t('namedTotal')}</p></div>
              <div><p className="text-xl font-bold">{bd.aggregate_total}</p><p className="text-sm text-secondary-500">{t('aggregateTotal')}</p></div>
              <div><p className="text-xl font-bold">{bd.total}</p><p className="text-sm text-secondary-500">{t('totalPeople')}</p></div>
            </div>
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead>
                  <tr><th>{t('ageGroup')}</th><th>{t('namedPeople')}</th><th>{t('aggregateOnly')}</th></tr>
                </thead>
                <tbody>
                  {POP_AGE_GROUPS.map((g) => (
                    <tr key={g}>
                      <td className="font-medium">{g}</td>
                      <td>{bd.age_groups[g]?.named ?? 0}</td>
                      <td>{bd.age_groups[g]?.aggregate ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader><CardTitle>{t('namedPeople')}</CardTitle></CardHeader>
        <CardContent>
          {members.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead>
                  <tr><th>{t('fullName')}</th><th>{t('relationship')}</th><th>{t('dateOfBirth')}</th><th>{t('popGender')}</th><th>{t('linkedAccount')}</th><th>{t('status')}</th></tr>
                </thead>
                <tbody>
                  {members.map((m) => (
                    <tr key={m.id}>
                      <td>
                        <Link to={`/population/persons/${m.id}`} className="text-primary-600 hover:text-primary-700 font-medium">{m.full_name}</Link>
                      </td>
                      <td>{m.family_relationship || t('notProvided')}</td>
                      <td>{m.date_of_birth ? new Date(m.date_of_birth).toLocaleDateString() : t('notProvided')}</td>
                      <td>{m.gender || t('notProvided')}</td>
                      <td>{m.user_id ? <Badge variant="secondary">{t('linkedAccount')} #{m.user_id}</Badge> : <span className="text-secondary-500">{t('noLoginAccount')}</span>}</td>
                      <td><Badge variant={m.member_status === 'active' ? 'success' : 'secondary'}>{m.member_status}</Badge></td>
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

      {isAdmin && (
        <Card>
          <CardHeader><CardTitle>{t('demographicCounts')}</CardTitle></CardHeader>
          <CardContent>
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                if (!countsEffectiveAt) { setError(t('error')); return; }
                saveCounts.mutate();
              }}
            >
              <p className="text-sm text-secondary-500">{t('aggregateOnly')}</p>
              {buckets.map((b, i) => (
                <div key={i} className="flex gap-2">
                  <Select options={POP_AGE_GROUPS.map((g) => ({ value: g, label: g }))} value={b.age_group} onChange={(e) => setBuckets(buckets.map((x, j) => (j === i ? { ...x, age_group: e.target.value } : x)))} className="w-32" />
                  <Select options={['female', 'male', 'unknown'].map((s) => ({ value: s, label: s }))} value={b.sex} onChange={(e) => setBuckets(buckets.map((x, j) => (j === i ? { ...x, sex: e.target.value } : x)))} className="w-32" />
                  <Input type="number" min={0} value={String(b.count)} onChange={(e) => setBuckets(buckets.map((x, j) => (j === i ? { ...x, count: Number(e.target.value) } : x)))} className="w-24" />
                  <Button type="button" variant="outline" size="sm" onClick={() => setBuckets(buckets.filter((_, j) => j !== i))}>{t('removeRow')}</Button>
                </div>
              ))}
              <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
                <Button type="button" variant="outline" size="sm" onClick={() => setBuckets([...buckets, { age_group: '0-4', sex: 'female', count: 0 }])}>{t('addRow')}</Button>
                <Input type="datetime-local" label={t('effectiveAt')} value={countsEffectiveAt} onChange={(e) => setCountsEffectiveAt(e.target.value)} className="w-full sm:w-64" />
                <Button type="submit" loading={saveCounts.isPending}>{t('save')}</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader><CardTitle>{t('movementHistory')}</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          {movements.isLoading ? (
            <LoadingSpinner />
          ) : (movements.data || []).length > 0 ? (
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead><tr><th>{t('location')}</th><th>{t('effectiveAt')}</th><th>{t('notes') || ''}</th></tr></thead>
                <tbody>
                  {(movements.data || []).map((mv) => (
                    <tr key={mv.id}>
                      <td>#{mv.location_id}</td>
                      <td>{new Date(mv.effective_from).toLocaleString()}{mv.effective_to ? ` → ${new Date(mv.effective_to).toLocaleString()}` : ''}</td>
                      <td>{mv.reason || t('notProvided')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-secondary-500">{t('popEmpty')}</p>
          )}
          {canOps && (
            <form
              className="grid grid-cols-1 sm:grid-cols-2 gap-4 border-t border-secondary-200 pt-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!moveLocationId || !moveEffectiveAt) { setError(t('error')); return; }
                recordMove.mutate();
              }}
            >
              <LocationSelect value={moveLocationId} onChange={setMoveLocationId} allowEmpty={false} />
              <Input type="datetime-local" label={t('effectiveAt')} value={moveEffectiveAt} onChange={(e) => setMoveEffectiveAt(e.target.value)} required />
              <Input label={t('reason') || ''} value={moveReason} onChange={(e) => setMoveReason(e.target.value)} className="sm:col-span-2" />
              <div><Button type="submit" loading={recordMove.isPending}>{t('recordMovement')}</Button></div>
            </form>
          )}
        </CardContent>
      </Card>

      {canOps && (
        <Card>
          <CardHeader><CardTitle>{t('splitHousehold')}</CardTitle></CardHeader>
          <CardContent>
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!splitEffectiveAt) { setError(t('error')); return; }
                requestSplit.mutate();
              }}
            >
              <div>
                <p className="text-sm font-medium text-secondary-700 mb-2">{t('namedPeople')}</p>
                <div className="space-y-1">
                  {members.map((m) => (
                    <label key={m.id} className="flex items-center gap-2 text-sm">
                      <input type="checkbox" checked={splitMemberIds.includes(m.id)} onChange={(e) => toggleMember(m.id, e.target.checked)} />
                      {m.full_name}
                    </label>
                  ))}
                  {members.length === 0 && <p className="text-secondary-500 text-sm">{t('popEmpty')}</p>}
                </div>
              </div>
              <div>
                <div className="flex items-center justify-between mb-2">
                  <p className="text-sm font-medium text-secondary-700">{t('aggregateOnly')}</p>
                  <Button type="button" variant="outline" size="sm" onClick={() => setSplitBuckets([...splitBuckets, { age_group: '0-4', sex: 'female', count: 0 }])}>{t('addRow')}</Button>
                </div>
                {splitBuckets.map((b, i) => (
                  <div key={i} className="flex gap-2 mb-2">
                    <Select options={POP_AGE_GROUPS.map((g) => ({ value: g, label: g }))} value={b.age_group} onChange={(e) => setSplitBuckets(splitBuckets.map((x, j) => (j === i ? { ...x, age_group: e.target.value } : x)))} className="w-32" />
                    <Select options={['female', 'male', 'unknown'].map((s) => ({ value: s, label: s }))} value={b.sex} onChange={(e) => setSplitBuckets(splitBuckets.map((x, j) => (j === i ? { ...x, sex: e.target.value } : x)))} className="w-32" />
                    <Input type="number" min={0} value={String(b.count)} onChange={(e) => setSplitBuckets(splitBuckets.map((x, j) => (j === i ? { ...x, count: Number(e.target.value) } : x)))} className="w-24" />
                    <Button type="button" variant="outline" size="sm" onClick={() => setSplitBuckets(splitBuckets.filter((_, j) => j !== i))}>{t('removeRow')}</Button>
                  </div>
                ))}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input type="datetime-local" label={t('effectiveAt')} value={splitEffectiveAt} onChange={(e) => setSplitEffectiveAt(e.target.value)} required />
                <Input label={t('registeredHead')} value={splitHead} onChange={(e) => setSplitHead(e.target.value)} inputMode="numeric" />
                <LocationSelect label={t('toHousehold')} value={splitDestLocation} onChange={setSplitDestLocation} />
                <Input label={t('reason') || ''} value={splitReason} onChange={(e) => setSplitReason(e.target.value)} />
              </div>
              <Button type="submit" loading={requestSplit.isPending}>{t('splitHousehold')}</Button>
            </form>
          </CardContent>
        </Card>
      )}

      {canApprove && (
        <Card>
          <CardHeader><CardTitle>{t('splitRequestId')}</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
              <Input label={t('splitRequestId')} value={splitIdInput} onChange={(e) => setSplitIdInput(e.target.value)} inputMode="numeric" className="w-full sm:w-48" />
              <Button variant="outline" onClick={() => splitIdInput && loadSplit.mutate()} disabled={loadSplit.isPending}>{t('search')}</Button>
            </div>
            {splitData && (
              <div className="text-sm space-y-2">
                <p>
                  <span className="text-secondary-500">{t('status')}: </span>
                  <Badge variant="secondary">{splitData.status}</Badge>
                </p>
                <p><span className="text-secondary-500">{t('household')}: </span>#{splitData.parent_household_id}</p>
                <p><span className="text-secondary-500">{t('namedPeople')}: </span><span className="font-mono">{splitData.member_ids_json}</span></p>
                {splitData.rejection_reason && <p><span className="text-secondary-500">{t('rejectionReason')}: </span>{splitData.rejection_reason}</p>}
                {splitData.status === 'pending' && (
                  <div className="flex flex-col sm:flex-row gap-3 sm:items-end pt-2">
                    <Button onClick={() => approveSplit.mutate()} loading={approveSplit.isPending}>{t('approveSplit')}</Button>
                    <Input label={t('rejectionReason')} value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} className="w-full sm:w-64" />
                    <Button variant="outline" onClick={() => rejectReason.trim() && rejectSplitMut.mutate()} loading={rejectSplitMut.isPending}>{t('rejectSplit')}</Button>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
