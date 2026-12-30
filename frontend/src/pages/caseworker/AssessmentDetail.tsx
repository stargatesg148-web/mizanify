import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, ClipboardList, Send, CheckCircle2, GitBranch, AlertCircle, FileText } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Textarea, Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';

const statusVariant: Record<string, 'success' | 'warning' | 'danger' | 'secondary' | 'info'> = {
  draft: 'secondary', in_review: 'info', needs_more_information: 'warning', completed: 'success', superseded: 'secondary',
};
const availabilityVariant: Record<string, 'success' | 'warning' | 'danger' | 'secondary'> = {
  available: 'success', limited: 'warning', temporarily_unavailable: 'danger', unknown: 'secondary',
};

export default function AssessmentDetail() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const assessmentId = Number(id);
  const [showReview, setShowReview] = useState(false);

  const { data: assessment, isLoading, error } = useQuery({
    queryKey: ['assessment', assessmentId],
    queryFn: () => api.getAssessment(assessmentId),
    enabled: !Number.isNaN(assessmentId),
  });

  const { data: matches } = useQuery({
    queryKey: ['assessment-matches', assessmentId],
    queryFn: () => api.getServiceMatches(assessmentId),
    enabled: !Number.isNaN(assessmentId) && !!assessment,
  });

  const submit = useMutation({
    mutationFn: () => api.submitAssessment(assessmentId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['assessment', assessmentId] }),
  });

  const review = useMutation({
    mutationFn: ({ comments, outcome }: { comments: string; outcome: string }) => api.reviewAssessment(assessmentId, comments, outcome),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assessment', assessmentId] });
      setShowReview(false);
    },
  });

  const revise = useMutation({
    mutationFn: () => api.reviseAssessment(assessmentId),
    onSuccess: (a) => navigate(`/assessments/${a.id}`),
  });

  if (isLoading) return <LoadingSpinner size="lg" />;
  if (error || !assessment) {
    return (
      <div className="space-y-4">
        <Link to="/assessments" className="inline-flex items-center text-secondary-600 hover:text-secondary-900"><ArrowLeft className="w-4 h-4 mr-2" />{t('needsAssessment')}</Link>
        <Card className="text-center py-12"><AlertCircle className="w-12 h-12 mx-auto text-secondary-300 mb-4" /><h3 className="text-lg font-medium text-secondary-900">{t('notFound')}</h3></Card>
      </div>
    );
  }

  const role = user?.role || '';
  const canReview = ['supervisor', 'org_admin', 'platform_admin'].includes(role);
  const canEdit = ['case_worker', 'supervisor', 'org_admin', 'platform_admin'].includes(role);

  return (
    <div className="space-y-6">
      <Link to="/assessments" className="inline-flex items-center text-secondary-600 hover:text-secondary-900"><ArrowLeft className="w-4 h-4 mr-2" />{t('needsAssessment')}</Link>

      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('assessment')} #{assessment.id} · {t('revision')} {assessment.revision}</h1>
          <div className="flex items-center gap-2 mt-2">
            <Badge variant={statusVariant[assessment.status] || 'secondary'}>{t(assessment.status)}</Badge>
            {assessment.household_id && <Badge variant="secondary">{t('household')} #{assessment.household_id}</Badge>}
            {assessment.request_id && <Badge variant="secondary">{t('request')} #{assessment.request_id}</Badge>}
          </div>
        </div>
        <div className="flex gap-2">
          {assessment.status === 'draft' && canEdit && (
            <Button onClick={() => submit.mutate()} loading={submit.isPending}><Send className="w-4 h-4 mr-2" />{t('submitForReview')}</Button>
          )}
          {assessment.status === 'in_review' && canReview && (
            <Button onClick={() => setShowReview(true)}><CheckCircle2 className="w-4 h-4 mr-2" />{t('recordFindings')}</Button>
          )}
          {['completed', 'superseded', 'needs_more_information'].includes(assessment.status) && canEdit && (
            <Button variant="outline" onClick={() => revise.mutate()} loading={revise.isPending}><GitBranch className="w-4 h-4 mr-2" />{t('newRevision')}</Button>
          )}
        </div>
      </div>

      <div className="p-3 rounded-lg bg-primary-50 text-primary-800 text-sm">{t('assessmentDisclaimer')}</div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader><CardTitle>{t('structuredNeeds')}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {assessment.needs.length > 0 ? assessment.needs.map((n) => (
                <div key={n.id} className="p-3 border border-secondary-200 rounded-lg">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-secondary-900 text-sm">{t(n.category)}</span>
                    <div className="flex gap-1">
                      <Badge variant="secondary" size="sm">{t(n.source)}</Badge>
                      <Badge variant={n.status === 'confirmed' ? 'success' : n.status === 'needs_clarification' ? 'warning' : 'secondary'} size="sm">{t(n.status)}</Badge>
                    </div>
                  </div>
                  {n.description && <p className="text-sm text-secondary-600 mt-1">{n.description}</p>}
                  {n.missing_info && <p className="text-xs text-yellow-700 mt-1">{t('missing')}: {n.missing_info}</p>}
                  {n.reviewer_observations && <p className="text-xs text-secondary-500 mt-1">{t('reviewerObservations')}: {n.reviewer_observations}</p>}
                </div>
              )) : <p className="text-sm text-secondary-500">{t('noNeeds')}</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>{t('informationSources')}</CardTitle></CardHeader>
            <CardContent>
              <p className="text-sm text-secondary-700 whitespace-pre-wrap">{assessment.information_sources || t('notProvided')}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>{t('missingInformation')}</CardTitle></CardHeader>
            <CardContent>
              <p className="text-sm text-secondary-700 whitespace-pre-wrap">{assessment.missing_information || t('none')}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>{t('potentialMatches')}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {matches && matches.length > 0 ? matches.map((m) => (
                <div key={m.service_id} className="p-3 border border-secondary-200 rounded-lg">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-secondary-900 text-sm">{m.name}</span>
                    <Badge variant={availabilityVariant[m.availability] || 'secondary'} size="sm">{t(m.availability)}</Badge>
                  </div>
                  <p className="text-xs text-secondary-500 mt-1">{m.reason}</p>
                  {m.coverage_area && <p className="text-xs text-secondary-500">{t('coverageArea')}: {m.coverage_area}</p>}
                  {m.unmet_requirements.length > 0 && (
                    <p className="text-xs text-secondary-500 mt-1">{t('requirementsToReview')}: {m.unmet_requirements.join(', ')}</p>
                  )}
                  <p className="text-xs text-primary-600 mt-1">{t('matchNotEligibility')}</p>
                </div>
              )) : <p className="text-sm text-secondary-500">{t('noMatches')}</p>}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader><CardTitle>{t('reviewerFindings')}</CardTitle></CardHeader>
            <CardContent>
              <p className="text-sm text-secondary-700 whitespace-pre-wrap">{assessment.reviewer_comments || t('none')}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>{t('assessmentHistory')}</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {assessment.history.map((h) => (
                <div key={h.id} className="text-sm border-l-2 border-secondary-200 pl-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-secondary-800">{t(h.new_status)}</span>
                    <span className="text-xs text-secondary-400">{new Date(h.created_at).toLocaleString()}</span>
                  </div>
                  {h.reason && <p className="text-xs text-secondary-500">{h.reason}</p>}
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-6 space-y-2 text-sm">
              {assessment.household_id && (
                <Link to="/household" className="text-primary-600 hover:underline flex items-center gap-1"><FileText className="w-4 h-4" />{t('household')} #{assessment.household_id}</Link>
              )}
              {assessment.request_id && (
                <Link to={`/worker/cases/${assessment.request_id}`} className="text-primary-600 hover:underline flex items-center gap-1"><ClipboardList className="w-4 h-4" />{t('request')} #{assessment.request_id}</Link>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {showReview && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowReview(false)}>
          <div className="bg-white rounded-xl w-full max-w-md p-6 space-y-4" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-lg font-semibold text-secondary-900">{t('recordFindings')}</h3>
            <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); review.mutate({ comments: String(fd.get('comments') ?? ''), outcome: String(fd.get('outcome') ?? 'completed') }); }}>
              <Textarea label={t('reviewerComments')} name="comments" rows={3} required />
              <div className="mt-3">
                <Select label={t('outcome')} name="outcome" options={[{ value: 'completed', label: t('completed') }, { value: 'needs_more_information', label: t('needsMoreInformation') }]} />
              </div>
              <div className="flex gap-3 mt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowReview(false)}>{t('cancel')}</Button>
                <Button type="submit" className="flex-1" loading={review.isPending}>{t('save')}</Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}