import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { PackagePlus, Plus } from 'lucide-react';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input, Select } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, WarningBox, LocationSelect, OrgSelect, canAdminPop, canApprovePop, canRecordOps } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';

function newOperationKey(): string {
  const c = globalThis.crypto as Crypto | undefined;
  if (c && typeof c.randomUUID === 'function') return c.randomUUID();
  return `op-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

export default function Distributions() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = canAdminPop(user?.role);
  const canApprove = canApprovePop(user?.role);
  const canRecord = canRecordOps(user?.role);
  const [organizationId, setOrganizationId] = useState<number | undefined>(undefined);
  const [selectedCampaignId, setSelectedCampaignId] = useState<number>(0);
  const [error, setError] = useState<string | undefined>(undefined);
  const [notice, setNotice] = useState<string | undefined>(undefined);
  const [warnings, setWarnings] = useState<string[]>([]);

  const [campaignForm, setCampaignForm] = useState({ name: '', code: '', location_id: null as number | null, starts_at: '', ends_at: '', description: '' });
  const [itemForm, setItemForm] = useState({ item_name: '', unit: '', planned_quantity: '' });
  const [recordForm, setRecordForm] = useState({
    item_id: '', household_id: '', location_id: null as number | null, quantity: '1',
    distributed_at: '', receipt_reference: '', family_member_id: '', notes: '',
  });
  const [operationKey, setOperationKey] = useState(() => newOperationKey());
  const [voidingId, setVoidingId] = useState<number | null>(null);
  const [voidReason, setVoidReason] = useState('');
  const [distStatusFilter, setDistStatusFilter] = useState('');

  const scoped = user?.role !== 'platform_admin' || organizationId !== undefined;
  const campaigns = useQuery({
    queryKey: ['pop-campaigns', organizationId],
    queryFn: () => api.listCampaigns({ organization_id: organizationId }),
    enabled: scoped,
  });
  const items = useQuery({
    queryKey: ['pop-campaign-items', selectedCampaignId],
    queryFn: () => api.listCampaignItems(selectedCampaignId),
    enabled: selectedCampaignId > 0,
  });
  const households = useQuery({
    queryKey: ['pop-households-mini-dist', organizationId],
    queryFn: () => api.listPopulationHouseholds({ organization_id: organizationId }),
    enabled: scoped && canRecord,
  });
  const distributions = useQuery({
    queryKey: ['pop-distributions', organizationId, selectedCampaignId, distStatusFilter],
    queryFn: () => api.listDistributions({
      organization_id: organizationId,
      campaign_id: selectedCampaignId || undefined,
      status: distStatusFilter || undefined,
    }),
    enabled: scoped,
  });
  const coverage = useQuery({
    queryKey: ['pop-coverage', selectedCampaignId],
    queryFn: () => api.getDistributionCoverage(selectedCampaignId),
    enabled: selectedCampaignId > 0,
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['pop-campaigns'] });
    queryClient.invalidateQueries({ queryKey: ['pop-campaign-items'] });
    queryClient.invalidateQueries({ queryKey: ['pop-distributions'] });
    queryClient.invalidateQueries({ queryKey: ['pop-coverage'] });
  };
  const onErr = (e: unknown) => { setError(getApiErrorMessage(e)); setNotice(undefined); setWarnings([]); };

  const createCampaign = useMutation({
    mutationFn: () => api.createCampaign({
      organization_id: organizationId,
      name: campaignForm.name.trim(),
      code: campaignForm.code.trim(),
      location_id: campaignForm.location_id,
      starts_at: campaignForm.starts_at ? new Date(campaignForm.starts_at).toISOString() : null,
      ends_at: campaignForm.ends_at ? new Date(campaignForm.ends_at).toISOString() : null,
      description: campaignForm.description.trim() || undefined,
    }),
    onSuccess: (c) => {
      setError(undefined);
      setCampaignForm({ name: '', code: '', location_id: null, starts_at: '', ends_at: '', description: '' });
      setSelectedCampaignId(c.id);
      invalidateAll();
    },
    onError: onErr,
  });
  const activateCampaign = useMutation({ mutationFn: (id: number) => api.activateCampaign(id), onSuccess: invalidateAll, onError: onErr });
  const closeCampaign = useMutation({ mutationFn: (id: number) => api.closeCampaign(id), onSuccess: invalidateAll, onError: onErr });
  const createItem = useMutation({
    mutationFn: () => api.createCampaignItem(selectedCampaignId, {
      item_name: itemForm.item_name.trim(),
      unit: itemForm.unit.trim(),
      planned_quantity: itemForm.planned_quantity.trim() ? Number(itemForm.planned_quantity) : null,
    }),
    onSuccess: () => {
      setError(undefined);
      setItemForm({ item_name: '', unit: '', planned_quantity: '' });
      invalidateAll();
    },
    onError: onErr,
  });
  const record = useMutation({
    mutationFn: () => api.recordDistribution({
      campaign_id: selectedCampaignId,
      item_id: Number(recordForm.item_id),
      household_id: Number(recordForm.household_id),
      location_id: recordForm.location_id as number,
      quantity: Number(recordForm.quantity),
      distributed_at: new Date(recordForm.distributed_at).toISOString(),
      idempotency_key: operationKey,
      receipt_reference: recordForm.receipt_reference.trim() || null,
      family_member_id: recordForm.family_member_id.trim() ? Number(recordForm.family_member_id) : null,
      notes: recordForm.notes.trim() || undefined,
    }),
    onSuccess: (result) => {
      setError(undefined);
      setWarnings(result.warnings || []);
      setNotice(
        result.replayed
          ? `${t('replayed')} (#${result.distribution.id})`
          : `${t('recordDistribution')} (#${result.distribution.id})`,
      );
      // Rotate the operation key: the next submission is a new operation.
      setOperationKey(newOperationKey());
      invalidateAll();
    },
    onError: onErr,
  });
  const voidDist = useMutation({
    mutationFn: () => api.voidDistribution(voidingId as number, voidReason.trim()),
    onSuccess: () => {
      setError(undefined);
      setVoidingId(null);
      setVoidReason('');
      invalidateAll();
    },
    onError: onErr,
  });

  const campaignOptions = [
    { value: '0', label: '—' },
    ...(campaigns.data || []).map((c) => ({ value: String(c.id), label: `${c.name} (${c.code}) — ${c.status}` })),
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('aidDistributions')}</h1>
          <p className="text-secondary-500">{t('distributionCampaigns')}</p>
        </div>
        <OrgSelect value={organizationId} onChange={setOrganizationId} />
      </div>

      <ErrorBox message={error || (campaigns.isError ? getApiErrorMessage(campaigns.error) : undefined)} />
      {notice && <div className="rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">{notice}</div>}
      <WarningBox messages={warnings.length ? [`${t('duplicateWarning')}:`, ...warnings] : []} />

      {isAdmin && scoped && (
        <Card>
          <CardHeader><CardTitle>{t('createCampaign')}</CardTitle></CardHeader>
          <CardContent>
            <form
              className="grid grid-cols-1 sm:grid-cols-2 gap-4"
              onSubmit={(e) => { e.preventDefault(); if (campaignForm.name.trim() && campaignForm.code.trim()) createCampaign.mutate(); }}
            >
              <Input label={t('campaignName')} value={campaignForm.name} onChange={(e) => setCampaignForm({ ...campaignForm, name: e.target.value })} required />
              <Input label={t('locationCode')} value={campaignForm.code} onChange={(e) => setCampaignForm({ ...campaignForm, code: e.target.value })} required />
              <LocationSelect value={campaignForm.location_id} onChange={(v) => setCampaignForm({ ...campaignForm, location_id: v })} organizationId={organizationId} />
              <Input label={t('description')} value={campaignForm.description} onChange={(e) => setCampaignForm({ ...campaignForm, description: e.target.value })} />
              <Input type="datetime-local" label={t('effectiveAt')} value={campaignForm.starts_at} onChange={(e) => setCampaignForm({ ...campaignForm, starts_at: e.target.value })} />
              <Input type="datetime-local" label={t('effectiveAt')} value={campaignForm.ends_at} onChange={(e) => setCampaignForm({ ...campaignForm, ends_at: e.target.value })} />
              <div><Button type="submit" loading={createCampaign.isPending}><Plus className="w-4 h-4" /> {t('createCampaign')}</Button></div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader><CardTitle>{t('distributionCampaigns')}</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <Select
            label={t('campaign')}
            options={campaignOptions}
            value={String(selectedCampaignId)}
            onChange={(e) => setSelectedCampaignId(Number(e.target.value))}
            className="w-full sm:w-96"
          />
          {campaigns.isLoading ? (
            <LoadingSpinner />
          ) : (campaigns.data || []).length > 0 ? (
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead><tr><th>{t('campaign')}</th><th>{t('locationCode')}</th><th>{t('location')}</th><th>{t('status')}</th><th className="text-center">{t('actions')}</th></tr></thead>
                <tbody>
                  {(campaigns.data || []).map((c) => (
                    <tr key={c.id} className={c.id === selectedCampaignId ? 'bg-primary-50' : ''}>
                      <td className="font-medium">{c.name}</td>
                      <td className="font-mono">{c.code}</td>
                      <td>{c.location_id ? `#${c.location_id}` : t('notProvided')}</td>
                      <td><Badge variant={c.status === 'active' ? 'success' : 'secondary'}>{c.status}</Badge></td>
                      <td className="text-center">
                        <div className="flex justify-center gap-2">
                          <Button variant="outline" size="sm" onClick={() => setSelectedCampaignId(c.id)}>{t('campaignItems')}</Button>
                          {isAdmin && c.status === 'draft' && (
                            <Button variant="outline" size="sm" onClick={() => activateCampaign.mutate(c.id)}>{t('activateCampaign')}</Button>
                          )}
                          {isAdmin && c.status === 'active' && (
                            <Button variant="outline" size="sm" onClick={() => closeCampaign.mutate(c.id)}>{t('closeCampaign')}</Button>
                          )}
                        </div>
                      </td>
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

      {selectedCampaignId > 0 && (
        <>
          <Card>
            <CardHeader><CardTitle>{t('campaignItems')}</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <ErrorBox message={items.isError ? getApiErrorMessage(items.error) : undefined} />
              {items.isLoading ? (
                <LoadingSpinner />
              ) : (items.data || []).length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="table w-full">
                    <thead><tr><th>{t('itemName')}</th><th>{t('unit')}</th><th>{t('plannedQuantity')}</th></tr></thead>
                    <tbody>
                      {(items.data || []).map((it) => (
                        <tr key={it.id}><td className="font-medium">{it.item_name}</td><td>{it.unit}</td><td>{it.planned_quantity ?? '—'}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-secondary-500">{t('popEmpty')}</p>
              )}
              {isAdmin && (
                <form className="flex flex-col sm:flex-row gap-3 sm:items-end border-t border-secondary-200 pt-4" onSubmit={(e) => { e.preventDefault(); if (itemForm.item_name.trim() && itemForm.unit.trim()) createItem.mutate(); }}>
                  <Input label={t('itemName')} value={itemForm.item_name} onChange={(e) => setItemForm({ ...itemForm, item_name: e.target.value })} required />
                  <Input label={t('unit')} value={itemForm.unit} onChange={(e) => setItemForm({ ...itemForm, unit: e.target.value })} required />
                  <Input type="number" min={0} label={t('plannedQuantity')} value={itemForm.planned_quantity} onChange={(e) => setItemForm({ ...itemForm, planned_quantity: e.target.value })} />
                  <Button type="submit" loading={createItem.isPending}><Plus className="w-4 h-4" /> {t('addItem')}</Button>
                </form>
              )}
            </CardContent>
          </Card>

          {canRecord && (
            <Card>
              <CardHeader><CardTitle>{t('recordDistribution')}</CardTitle></CardHeader>
              <CardContent>
                <form
                  className="grid grid-cols-1 sm:grid-cols-2 gap-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!recordForm.item_id || !recordForm.household_id || !recordForm.location_id || !recordForm.distributed_at || Number(recordForm.quantity) <= 0) {
                      setError(t('error'));
                      return;
                    }
                    record.mutate();
                  }}
                >
                  <Select
                    label={t('campaignItems')}
                    options={[{ value: '', label: '—' }, ...(items.data || []).map((it) => ({ value: String(it.id), label: `${it.item_name} (${it.unit})` }))]}
                    value={recordForm.item_id}
                    onChange={(e) => setRecordForm({ ...recordForm, item_id: e.target.value })}
                    required
                  />
                  <Select
                    label={t('household')}
                    options={[{ value: '', label: '—' }, ...(households.data || []).map((h) => ({ value: String(h.id), label: h.household_reference }))]}
                    value={recordForm.household_id}
                    onChange={(e) => setRecordForm({ ...recordForm, household_id: e.target.value })}
                    required
                  />
                  <LocationSelect value={recordForm.location_id} onChange={(v) => setRecordForm({ ...recordForm, location_id: v })} organizationId={organizationId} allowEmpty={false} />
                  <Input type="number" min={1} label={t('quantity')} value={recordForm.quantity} onChange={(e) => setRecordForm({ ...recordForm, quantity: e.target.value })} required />
                  <Input type="datetime-local" label={t('effectiveAt')} value={recordForm.distributed_at} onChange={(e) => setRecordForm({ ...recordForm, distributed_at: e.target.value })} required />
                  <Input label={t('receiptReference')} value={recordForm.receipt_reference} onChange={(e) => setRecordForm({ ...recordForm, receipt_reference: e.target.value })} />
                  <Input label={t('popPersonId')} value={recordForm.family_member_id} onChange={(e) => setRecordForm({ ...recordForm, family_member_id: e.target.value })} inputMode="numeric" />
                  <Input label={t('notes')} value={recordForm.notes} onChange={(e) => setRecordForm({ ...recordForm, notes: e.target.value })} />
                  <Input label="idempotency_key" value={operationKey} readOnly className="sm:col-span-2" />
                  <div className="sm:col-span-2 flex gap-2">
                    <Button type="submit" loading={record.isPending}><PackagePlus className="w-4 h-4" /> {t('recordDistribution')}</Button>
                    <Button type="button" variant="outline" onClick={() => setOperationKey(newOperationKey())}>{t('newOperationKey')}</Button>
                  </div>
                </form>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader><CardTitle>{t('coverage')}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <ErrorBox message={coverage.isError ? getApiErrorMessage(coverage.error) : undefined} />
              {coverage.isFetching && !coverage.data ? (
                <LoadingSpinner />
              ) : coverage.data ? (
                <>
                  <div className="grid grid-cols-3 gap-4 text-center">
                    <div><p className="text-xl font-bold">{coverage.data.denominator_count}</p><p className="text-sm text-secondary-500">{t('denominator')}</p></div>
                    <div><p className="text-xl font-bold">{coverage.data.received_count}</p><p className="text-sm text-secondary-500">{t('received')}</p></div>
                    <div><p className="text-xl font-bold">{coverage.data.not_received_count}</p><p className="text-sm text-secondary-500">{t('notReceived')}</p></div>
                  </div>
                  <p className="text-sm"><span className="text-secondary-500">{t('received')}: </span><span className="font-mono">{coverage.data.received_household_ids.join(', ') || '—'}</span></p>
                  <p className="text-sm"><span className="text-secondary-500">{t('notReceived')}: </span><span className="font-mono">{coverage.data.not_received_household_ids.join(', ') || '—'}</span></p>
                </>
              ) : (
                <p className="text-secondary-500">{t('popEmpty')}</p>
              )}
            </CardContent>
          </Card>
        </>
      )}

      <Card>
        <CardHeader><CardTitle>{t('distributionHistory')}</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <Select
            label={t('status')}
            options={[
              { value: '', label: t('allStatuses') },
              { value: 'recorded', label: 'recorded' },
              { value: 'voided', label: 'voided' },
            ]}
            value={distStatusFilter}
            onChange={(e) => setDistStatusFilter(e.target.value)}
            className="w-full sm:w-48"
          />
          <ErrorBox message={distributions.isError ? getApiErrorMessage(distributions.error) : undefined} />
          {distributions.isLoading ? (
            <LoadingSpinner />
          ) : (distributions.data || []).length > 0 ? (
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead>
                  <tr><th>#</th><th>{t('effectiveAt')}</th><th>{t('household')}</th><th>{t('campaignItems')}</th><th>{t('quantity')}</th><th>{t('location')}</th><th>{t('receiptReference')}</th><th>{t('status')}</th>{canApprove && <th className="text-center">{t('actions')}</th>}</tr>
                </thead>
                <tbody>
                  {(distributions.data || []).map((d) => (
                    <tr key={d.id}>
                      <td className="font-mono">{d.id}</td>
                      <td>{new Date(d.distributed_at).toLocaleString()}</td>
                      <td><Link to={`/population/households/${d.household_id}`} className="text-primary-600 hover:text-primary-700">#{d.household_id}</Link></td>
                      <td>#{d.item_id}</td>
                      <td>{d.quantity}</td>
                      <td>{d.location_name_snapshot}</td>
                      <td className="font-mono">{d.receipt_reference || '—'}</td>
                      <td><Badge variant={d.status === 'recorded' ? 'success' : 'secondary'}>{d.status}</Badge></td>
                      {canApprove && (
                        <td className="text-center">
                          {d.status === 'recorded' && voidingId !== d.id && (
                            <Button variant="outline" size="sm" onClick={() => { setVoidingId(d.id); setVoidReason(''); }}>{t('voidDistribution')}</Button>
                          )}
                          {voidingId === d.id && (
                            <div className="flex gap-2 justify-center">
                              <Input label={t('voidReason')} value={voidReason} onChange={(e) => setVoidReason(e.target.value)} />
                              <Button size="sm" onClick={() => voidReason.trim() && voidDist.mutate()} loading={voidDist.isPending}>{t('voidDistribution')}</Button>
                              <Button variant="outline" size="sm" onClick={() => setVoidingId(null)}>{t('cancel')}</Button>
                            </div>
                          )}
                        </td>
                      )}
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
    </div>
  );
}
