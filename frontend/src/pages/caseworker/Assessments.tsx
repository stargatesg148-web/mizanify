import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Plus, ClipboardList, X, AlertCircle } from 'lucide-react';
import { api } from '../../services/api';
import type { NeedsAssessment } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea, Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const CATEGORIES = [
  { value: 'food', labelKey: 'foodAndBasicNeeds' },
  { value: 'cash', labelKey: 'cashAssistance' },
  { value: 'shelter', labelKey: 'shelterAndHousing' },
  { value: 'health', labelKey: 'healthRelatedNeeds' },
  { value: 'education', labelKey: 'education' },
  { value: 'protection', labelKey: 'protection' },
  { value: 'disability', labelKey: 'disabilityRelatedSupport' },
  { value: 'livelihood', labelKey: 'livelihoodAndEmployment' },
  { value: 'emergency', labelKey: 'emergencyNeeds' },
  { value: 'other', labelKey: 'other' },
];

const NEED_STATUS = [
  { value: 'confirmed', labelKey: 'confirmed' },
  { value: 'reported', labelKey: 'reportedNotVerified' },
  { value: 'unknown', labelKey: 'unknown' },
  { value: 'not_provided', labelKey: 'notProvided' },
  { value: 'not_applicable', labelKey: 'notApplicable' },
  { value: 'needs_clarification', labelKey: 'requiresClarification' },
];

const SOURCE = [
  { value: 'beneficiary', labelKey: 'sourceBeneficiary' },
  { value: 'household', labelKey: 'sourceHousehold' },
  { value: 'request', labelKey: 'sourceRequest' },
  { value: 'verified', labelKey: 'sourceVerified' },
  { value: 'unknown', labelKey: 'unknown' },
];

type NeedDraft = { category: string; description: string; source: string; status: string };

const statusVariant: Record<string, 'success' | 'warning' | 'danger' | 'secondary' | 'info'> = {
  draft: 'secondary',
  in_review: 'info',
  needs_more_information: 'warning',
  completed: 'success',
  superseded: 'secondary',
};

export default function Assessments() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [needs, setNeeds] = useState<NeedDraft[]>([]);
  const [error, setError] = useState<string | null>(null);

  const { data: assessments, isLoading } = useQuery({
    queryKey: ['assessments'],
    queryFn: () => api.listAssessments(),
  });

  const createAssessment = useMutation({
    mutationFn: (payload: { household_id?: number; request_id?: number; information_sources?: string; missing_information?: string; needs: NeedDraft[] }) =>
      api.createAssessment({ organization_id: user?.organization_id ?? 1, ...payload }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assessments'] });
      setShowModal(false);
      setNeeds([]);
      setError(null);
    },
    onError: (e: any) => setError(e.response?.data?.detail || t('error')),
  });

  const openCreate = () => {
    setNeeds([{ category: 'food', description: '', source: 'beneficiary', status: 'reported' }]);
    setError(null);
    setShowModal(true);
  };

  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    createAssessment.mutate({
      household_id: fd.get('household_id') ? Number(fd.get('household_id')) : undefined,
      request_id: fd.get('request_id') ? Number(fd.get('request_id')) : undefined,
      information_sources: String(fd.get('information_sources') ?? '') || undefined,
      missing_information: String(fd.get('missing_information') ?? '') || undefined,
      needs,
    });
  };

  if (isLoading) return <LoadingSpinner size="lg" />;

  const list = assessments || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('needsAssessment')}</h1>
          <p className="text-secondary-500">{t('assessmentDisclaimerShort')}</p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="w-4 h-4 mr-2" />
          {t('newAssessment')}
        </Button>
      </div>

      {list.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {list.map((a: NeedsAssessment) => (
            <Link key={a.id} to={`/assessments/${a.id}`}>
              <Card className="hover:shadow-md transition-shadow h-full">
                <CardContent className="p-6">
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center">
                      <ClipboardList className="w-6 h-6 text-primary-600" />
                    </div>
                    <Badge variant={statusVariant[a.status] || 'secondary'} size="sm">{t(a.status)}</Badge>
                  </div>
                  <h3 className="font-semibold text-secondary-900">
                    {t('assessment')} #{a.id} · {t('revision')} {a.revision}
                  </h3>
                  <p className="text-sm text-secondary-500 mt-1">
                    {a.household_id ? `${t('household')} #${a.household_id}` : t('unassigned')}
                    {a.request_id ? ` · ${t('request')} #${a.request_id}` : ''}
                  </p>
                  <p className="text-xs text-secondary-400 mt-2">{new Date(a.updated_at).toLocaleString()}</p>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      ) : (
        <Card className="text-center py-12">
          <ClipboardList className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noAssessments')}</h3>
          <Button onClick={openCreate}>
            <Plus className="w-4 h-4 mr-2" />
            {t('newAssessment')}
          </Button>
        </Card>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center p-4 border-b border-secondary-200">
              <h3 className="text-lg font-semibold text-secondary-900">{t('newAssessment')}</h3>
              <Button variant="ghost" size="sm" onClick={() => setShowModal(false)}><X className="w-5 h-5" /></Button>
            </div>
            <form onSubmit={submit} className="p-6 space-y-4">
              {error && (
                <div className="p-3 rounded-lg bg-red-50 text-red-700 border border-red-200 flex items-center gap-2 text-sm">
                  <AlertCircle className="w-4 h-4" />{error}
                </div>
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Input label={t('household')} name="household_id" type="number" placeholder={t('optional')} />
                <Input label={t('request')} name="request_id" type="number" placeholder={t('optional')} />
              </div>
              <Textarea label={t('informationSources')} name="information_sources" rows={2} />
              <Textarea label={t('missingInformation')} name="missing_information" rows={2} />

              <div>
                <div className="flex items-center justify-between mb-2">
                  <h4 className="font-medium text-secondary-900">{t('structuredNeeds')}</h4>
                  <Button type="button" variant="outline" size="sm" onClick={() => setNeeds([...needs, { category: 'food', description: '', source: 'beneficiary', status: 'reported' }])}>
                    <Plus className="w-4 h-4 mr-1" />{t('addNeed')}
                  </Button>
                </div>
                <div className="space-y-3">
                  {needs.map((n, i) => (
                    <div key={i} className="p-3 border border-secondary-200 rounded-lg space-y-2">
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                        <Select label={t('category')} options={CATEGORIES.map(c => ({ value: c.value, label: t(c.labelKey) }))}
                          value={n.category} onChange={(e) => setNeeds(needs.map((x, j) => j === i ? { ...x, category: e.target.value } : x))} />
                        <Select label={t('source')} options={SOURCE.map(s => ({ value: s.value, label: t(s.labelKey) }))}
                          value={n.source} onChange={(e) => setNeeds(needs.map((x, j) => j === i ? { ...x, source: e.target.value } : x))} />
                        <Select label={t('status')} options={NEED_STATUS.map(s => ({ value: s.value, label: t(s.labelKey) }))}
                          value={n.status} onChange={(e) => setNeeds(needs.map((x, j) => j === i ? { ...x, status: e.target.value } : x))} />
                      </div>
                      <Textarea label={t('description')} value={n.description}
                        onChange={(e) => setNeeds(needs.map((x, j) => j === i ? { ...x, description: e.target.value } : x))} rows={2} />
                      {needs.length > 1 && (
                        <Button type="button" variant="ghost" size="sm" className="text-red-600" onClick={() => setNeeds(needs.filter((_, j) => j !== i))}>{t('remove')}</Button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className={clsx('p-3 rounded-lg bg-primary-50 text-primary-800 text-xs')}>
                {t('assessmentDisclaimer')}
              </div>

              <div className="flex gap-3 pt-2">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowModal(false)}>{t('cancel')}</Button>
                <Button type="submit" className="flex-1" loading={createAssessment.isPending}>{t('create')}</Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}