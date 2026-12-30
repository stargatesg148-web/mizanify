import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MapPin, Pencil, Ban } from 'lucide-react';
import { api, getApiErrorMessage } from '../../services/api';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/Card';
import { Input, Select } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { ErrorBox, LocationSelect, OrgSelect, canAdminPop } from '../../components/population/PopulationControls';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import type { PopulationLocation } from '../../types';

const LOCATION_TYPES = [
  { value: 'camp', label: 'Camp' },
  { value: 'settlement', label: 'Settlement' },
  { value: 'area', label: 'Area' },
  { value: 'district', label: 'District' },
  { value: 'governorate', label: 'Governorate' },
  { value: 'country', label: 'Country' },
  { value: 'other', label: 'Other' },
];

export default function Locations() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = canAdminPop(user?.role);
  const [organizationId, setOrganizationId] = useState<number | undefined>(undefined);
  const [activeOnly, setActiveOnly] = useState(false);
  const [error, setError] = useState<string | undefined>(undefined);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState({ name: '', code: '', location_type: 'area', parent_id: null as number | null, description: '' });

  const scoped = user?.role !== 'platform_admin' || organizationId !== undefined;
  const query = useQuery({
    queryKey: ['pop-locations', organizationId, activeOnly],
    queryFn: () => api.listLocations({ organization_id: organizationId, active_only: activeOnly || undefined }),
    enabled: scoped,
  });

  const locations = useMemo(() => query.data || [], [query.data]);
  const depthOf = (loc: PopulationLocation): number => {
    const byId = new Map(locations.map((l) => [l.id, l]));
    let depth = 0;
    let cur: PopulationLocation | undefined = loc;
    const seen = new Set<number>();
    while (cur?.parent_id && byId.has(cur.parent_id) && !seen.has(cur.parent_id)) {
      seen.add(cur.parent_id);
      depth += 1;
      cur = byId.get(cur.parent_id);
    }
    return depth;
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        name: form.name.trim(),
        code: form.code.trim(),
        location_type: form.location_type,
        parent_id: form.parent_id,
        description: form.description.trim() || undefined,
      };
      if (editingId) {
        return api.updateLocation(editingId, payload, organizationId);
      }
      return api.createLocation({ ...payload, organization_id: organizationId });
    },
    onSuccess: () => {
      setError(undefined);
      setEditingId(null);
      setForm({ name: '', code: '', location_type: 'area', parent_id: null, description: '' });
      queryClient.invalidateQueries({ queryKey: ['pop-locations'] });
      queryClient.invalidateQueries({ queryKey: ['pop-locations-active'] });
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  const deactivateMutation = useMutation({
    mutationFn: (id: number) => api.deactivateLocation(id),
    onSuccess: () => {
      setError(undefined);
      queryClient.invalidateQueries({ queryKey: ['pop-locations'] });
      queryClient.invalidateQueries({ queryKey: ['pop-locations-active'] });
    },
    onError: (e) => setError(getApiErrorMessage(e)),
  });

  const startEdit = (loc: PopulationLocation) => {
    setEditingId(loc.id);
    setForm({
      name: loc.name,
      code: loc.code,
      location_type: loc.location_type,
      parent_id: loc.parent_id,
      description: loc.description || '',
    });
    setError(undefined);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('populationLocations')}</h1>
          <p className="text-secondary-500">{t('popEmpty')}</p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
          <label className="flex items-center gap-2 text-sm text-secondary-700">
            <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} />
            {t('available')}
          </label>
          <OrgSelect value={organizationId} onChange={setOrganizationId} />
        </div>
      </div>

      <ErrorBox message={error || (query.isError ? getApiErrorMessage(query.error) : undefined)} />

      {isAdmin && scoped && (
        <Card>
          <CardHeader>
            <CardTitle>{editingId ? t('edit') : t('createLocation')}</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              className="grid grid-cols-1 sm:grid-cols-2 gap-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!form.name.trim() || !form.code.trim()) {
                  setError(t('error'));
                  return;
                }
                saveMutation.mutate();
              }}
            >
              <Input label={t('locationName') || t('location')} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
              <Input label={t('locationCode')} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} required />
              <Select
                label={t('locationType')}
                options={LOCATION_TYPES}
                value={form.location_type}
                onChange={(e) => setForm({ ...form, location_type: e.target.value })}
              />
              <LocationSelect
                label={t('parentLocation')}
                value={form.parent_id}
                onChange={(v) => setForm({ ...form, parent_id: v })}
                organizationId={organizationId}
              />
              <Input label={t('notes') || ''} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="sm:col-span-2" />
              <div className="flex gap-2 sm:col-span-2">
                <Button type="submit" loading={saveMutation.isPending}>
                  {t('save')}
                </Button>
                {editingId && (
                  <Button type="button" variant="outline" onClick={() => { setEditingId(null); setForm({ name: '', code: '', location_type: 'area', parent_id: null, description: '' }); }}>
                    {t('cancel')}
                  </Button>
                )}
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        {query.isLoading ? (
          <CardContent className="py-10 flex justify-center"><LoadingSpinner size="lg" /></CardContent>
        ) : locations.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="table w-full">
              <thead>
                <tr>
                  <th>{t('location')}</th>
                  <th>{t('locationType')}</th>
                  <th>{t('locationCode')}</th>
                  <th>{t('status')}</th>
                  {isAdmin && <th className="text-center">{t('actions')}</th>}
                </tr>
              </thead>
              <tbody>
                {locations.map((loc) => (
                  <tr key={loc.id}>
                    <td className="font-medium">
                      <span className="flex items-center gap-1" style={{ paddingInlineStart: `${depthOf(loc) * 20}px` }}>
                        <MapPin className="w-4 h-4 text-secondary-400 shrink-0" />
                        {loc.name}
                        {loc.name_en ? <span className="text-secondary-400 text-sm">/ {loc.name_en}</span> : null}
                      </span>
                    </td>
                    <td>{loc.location_type}</td>
                    <td className="font-mono">{loc.code}</td>
                    <td>
                      <Badge variant={loc.is_active ? 'success' : 'secondary'}>
                        {loc.is_active ? t('active') : t('inactive')}
                      </Badge>
                    </td>
                    {isAdmin && (
                      <td className="text-center">
                        <div className="flex justify-center gap-2">
                          <Button variant="outline" size="sm" onClick={() => startEdit(loc)}>
                            <Pencil className="w-3 h-3" />
                          </Button>
                          {loc.is_active && (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={deactivateMutation.isPending}
                              onClick={() => {
                                if (window.confirm(t('deactivate'))) deactivateMutation.mutate(loc.id);
                              }}
                            >
                              <Ban className="w-3 h-3" />
                            </Button>
                          )}
                        </div>
                      </td>
                    )}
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
