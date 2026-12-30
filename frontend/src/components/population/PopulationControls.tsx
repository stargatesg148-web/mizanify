import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import { Select } from '../ui/Input';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import type { PopulationLocation } from '../../types';

// POP-005 role helpers mirror backend PopulationService guards exactly.
// Hiding actions is UX only; the backend remains the security authority.
export const POP_STAFF_ROLES = ['case_worker', 'supervisor', 'org_admin', 'platform_admin'];
export const canAdminPop = (role?: string) => role === 'org_admin' || role === 'platform_admin';
export const canApprovePop = (role?: string) =>
  role === 'supervisor' || role === 'org_admin' || role === 'platform_admin';
export const canRecordOps = (role?: string) => POP_STAFF_ROLES.includes(role || '');

/** Platform admins must name an organization explicitly (backend rule);
 *  other staff are scoped to their own organization automatically. */
export function OrgSelect({
  value,
  onChange,
}: {
  value: number | undefined;
  onChange: (organizationId: number | undefined) => void;
}) {
  const { user } = useAuth();
  const { t } = useLanguage();
  const { data } = useQuery({
    queryKey: ['pop-organizations'],
    queryFn: () => api.listOrganizations({ page: 1, page_size: 100, is_active: true }),
    enabled: user?.role === 'platform_admin',
  });
  if (user?.role !== 'platform_admin') return null;
  const options = [
    { value: '', label: t('selectOrganization') },
    ...(data?.items || []).map((o) => ({ value: String(o.id), label: `${o.name} (${o.code})` })),
  ];
  return (
    <Select
      label={t('organization')}
      options={options}
      value={value ? String(value) : ''}
      onChange={(e) => onChange(e.target.value ? Number(e.target.value) : undefined)}
      className="w-full sm:w-64"
    />
  );
}

/** Hierarchical location picker: options are indented by depth in the
 *  parent chain (backend allows arbitrary depth, no fixed levels). */
export function LocationSelect({
  value,
  onChange,
  organizationId,
  label,
  allowEmpty = true,
}: {
  value: number | null | undefined;
  onChange: (locationId: number | null) => void;
  organizationId?: number;
  label?: string;
  allowEmpty?: boolean;
}) {
  const { t } = useLanguage();
  const { data, isLoading } = useQuery({
    queryKey: ['pop-locations-active', organizationId],
    queryFn: () => api.listLocations({ organization_id: organizationId, active_only: true }),
  });
  const options = useMemo(() => {
    const locations: PopulationLocation[] = data || [];
    const byId = new Map(locations.map((l) => [l.id, l]));
    const depthOf = (loc: PopulationLocation): number => {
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
    const sorted = [...locations].sort((a, b) => a.name.localeCompare(b.name));
    const opts = sorted.map((l) => ({
      value: String(l.id),
      label: `${'— '.repeat(depthOf(l))}${l.name} [${l.location_type}]`,
    }));
    return allowEmpty ? [{ value: '', label: `— ${t('popEmpty')}` }, ...opts] : opts;
  }, [data, allowEmpty, t]);
  return (
    <Select
      label={label || t('location')}
      options={options}
      value={value ? String(value) : ''}
      onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
      disabled={isLoading}
      className="w-full"
    />
  );
}

export function ErrorBox({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      {message}
    </div>
  );
}

export function WarningBox({ messages }: { messages?: string[] }) {
  if (!messages || messages.length === 0) return null;
  return (
    <div role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 space-y-1">
      {messages.map((m, i) => (
        <p key={i}>{m}</p>
      ))}
    </div>
  );
}
