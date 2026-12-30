import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useParams, Link } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { ArrowLeft, Eye, Edit2, FileText, Clock, User, MessageSquare, AlertCircle, CheckCircle, XCircle, MoreVertical, Send, Paperclip, Download } from 'lucide-react';
import { api, AssistanceRequestDetail, CaseNote, AdditionalInfoRequest } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent, CardDescription } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Textarea } from '../../components/ui/Input';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const noteSchema = z.object({
  content: z.string().min(1, 'Note cannot be empty'),
  is_internal: z.boolean(),
});

const infoResponseSchema = z.object({
  response: z.string().min(1, 'Response cannot be empty'),
});

type NoteForm = z.infer<typeof noteSchema>;
type InfoResponseForm = z.infer<typeof infoResponseSchema>;

export default function BeneficiaryRequestDetail() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const requestId = parseInt(id || '0', 10);
  const [activeTab, setActiveTab] = useState<'details' | 'timeline' | 'notes' | 'info'>('details');
  const [showNoteModal, setShowNoteModal] = useState(false);
  const [respondingToInfo, setRespondingToInfo] = useState<AdditionalInfoRequest | null>(null);

  const { data: request, isLoading } = useQuery({
    queryKey: ['request-detail', requestId],
    queryFn: () => api.getRequest(requestId),
    enabled: !!requestId,
  });

  const updateStatus = useMutation({
    mutationFn: ({ status, reason }: { status: string; reason?: string }) => api.updateRequestStatus(requestId, status as any, reason),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] }),
  });

  const addNote = useMutation({
    mutationFn: (data: NoteForm) => api.addCaseNote(requestId, data.content, data.is_internal),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      setShowNoteModal(false);
    },
  });

  const respondToInfo = useMutation({
    mutationFn: ({ infoId, response }: { infoId: number; response: string }) => api.respondAdditionalInfo(infoId, response),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      setRespondingToInfo(null);
    },
  });

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  if (!request) {
    return (
      <div className="text-center py-12">
        <FileText className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
        <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('requestNotFound')}</h3>
        <Link to="/requests">
          <Button>{t('backToRequests')}</Button>
        </Link>
      </div>
    );
  }

  const isWorker = ['case_worker', 'supervisor', 'org_admin', 'platform_admin'].includes(user?.role || '');
  const canEdit = isWorker && request.status !== 'closed' && request.status !== 'cancelled';

  const statusHistory = request.status_history || [];
  const caseNotes = request.case_notes || [];
  const infoRequests = request.additional_info_requests || [];

  const publicNotes = caseNotes.filter(n => !n.is_internal);
  const internalNotes = caseNotes.filter(n => n.is_internal);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link to="/requests">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="w-4 h-4 mr-1" />
            {t('backToRequests')}
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('requestDetails')}</h1>
          <p className="text-secondary-500">{request.request_number} • {request.service?.name}</p>
        </div>
        <div className="flex-1" />
        <div className="flex items-center gap-3">
          <StatusBadge status={request.status} />
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-secondary-200">
        <nav className="flex gap-4" aria-label="Request tabs">
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'details' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('details')}>
            <Eye className="w-4 h-4 inline mr-1" /> {t('details')}
          </button>
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'timeline' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('timeline')}>
            <Clock className="w-4 h-4 inline mr-1" /> {t('timeline')}
          </button>
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'notes' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('notes')}>
            <MessageSquare className="w-4 h-4 inline mr-1" /> {t('notes')} {publicNotes.length > 0 && <span className="ml-1 px-1.5 py-0.5 text-xs bg-primary-100 text-primary-600 rounded">{publicNotes.length}</span>}
          </button>
          {(user?.role !== 'beneficiary' || infoRequests.some(i => !i.is_satisfied)) && (
            <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'info' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('info')}>
              <AlertCircle className="w-4 h-4 inline mr-1" /> {t('additionalInfo')} {infoRequests.filter(i => !i.is_satisfied).length > 0 && <span className="ml-1 px-1.5 py-0.5 text-xs bg-red-100 text-red-600 rounded">{infoRequests.filter(i => !i.is_satisfied).length}</span>}
            </button>
          )}
        </nav>
      </div>

      {/* Tab Content */}
      {activeTab === 'details' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>{t('needDescription')}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-secondary-700 whitespace-pre-wrap">{request.need_description}</p>
                {request.need_description_en && (
                  <div className="mt-4 p-4 bg-secondary-50 rounded-lg">
                    <p className="text-sm text-secondary-500 mb-1">{t('englishTranslation')}</p>
                    <p className="text-secondary-700">{request.need_description_en}</p>
                  </div>
                )}
              </CardContent>
            </Card>

            {request.additional_info && (
              <Card>
                <CardHeader>
                  <CardTitle>{t('additionalInfo')}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-secondary-700 whitespace-pre-wrap">{request.additional_info}</p>
                </CardContent>
              </Card>
            )}

            {request.ai_summary && (
              <Card className="border-primary-200 bg-primary-50">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-primary-800">
                    <Paperclip className="w-4 h-4" />
                    {t('aiAnalysis')}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-secondary-700">{request.ai_summary}</p>
                  <div className="mt-4 grid gap-2 sm:grid-cols-3 text-sm">
                    <div className="p-2 bg-white rounded">
                      <p className="text-primary-600 font-medium">{t('aiPriority')}: {request.ai_priority}/100</p>
                    </div>
                    <div className="p-2 bg-white rounded">
                      <p className="text-primary-600 font-medium">{t('aiUncertainty')}: {request.ai_uncertainty}%</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>{t('requestInfo')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <dl className="space-y-3">
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('requestNumber')}</dt>
                    <dd className="font-mono font-medium">{request.request_number}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('serviceType')}</dt>
                    <dd>{request.service?.name}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('submittedDate')}</dt>
                    <dd>{request.submitted_at ? new Date(request.submitted_at).toLocaleDateString() : t('notSubmitted')}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('priority')}</dt>
                    <dd><Badge variant="secondary">{request.priority}</Badge></dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('assignedWorker')}</dt>
                    <dd>{request.assigned_worker?.full_name || t('unassigned')}</dd>
                  </div>
                </dl>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>{t('beneficiaryInfo')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-primary-100 flex items-center justify-center">
                    <User className="w-5 h-5 text-primary-600" />
                  </div>
                  <div>
                    <p className="font-medium">{request.beneficiary?.full_name}</p>
                    <p className="text-sm text-secondary-500">{request.beneficiary?.email}</p>
                  </div>
                </div>
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('phone')}</dt>
                    <dd>{request.beneficiary?.phone || '-'}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('nationalId')}</dt>
                    <dd>{request.beneficiary?.national_id || '-'}</dd>
                  </div>
                </dl>
              </CardContent>
            </Card>

            {canEdit && (
              <Card>
                <CardContent className="space-y-3">
                  <Button
                    variant={request.status === 'draft' ? 'primary' : 'outline'}
                    className="w-full"
                    onClick={() => updateStatus.mutate({ status: 'submitted', reason: t('submittedByBeneficiary') })}
                    disabled={request.status !== 'draft' || updateStatus.isPending}
                    loading={updateStatus.isPending}
                  >
                    <Send className="w-4 h-4 mr-2" />
                    {t('submitRequest')}
                  </Button>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      )}

      {activeTab === 'timeline' && (
        <Card>
          <CardContent>
            <div className="space-y-6">
              {statusHistory.length > 0 ? (
                statusHistory.map((history, index) => (
                  <div key={history.id} className="flex gap-4 relative">
                    <div className="flex flex-col items-center">
                      <div className={clsx('w-3 h-3 rounded-full border-2 border-white z-10', index === 0 ? 'bg-primary-600' : 'bg-secondary-300')} />
                      {index < statusHistory.length - 1 && <div className="w-0.5 h-full bg-secondary-200" />}
                    </div>
                    <div className="flex-1 p-4 bg-secondary-50 rounded-lg">
                      <div className="flex items-center justify-between">
                        <StatusBadge status={history.new_status} />
                        <span className="text-sm text-secondary-500">
                          {new Date(history.created_at).toLocaleString()}
                        </span>
                      </div>
                      {history.reason && <p className="mt-1 text-sm text-secondary-600">{history.reason}</p>}
                      <p className="mt-1 text-xs text-secondary-400">{t('changedBy')} {history.changed_by_user?.full_name || history.changed_by}</p>
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-center text-secondary-500 py-8">{t('noStatusHistory')}</p>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {activeTab === 'notes' && (
        <div className="space-y-6">
          {(user?.role !== 'beneficiary' || internalNotes.length > 0) && (
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>{user?.role === 'beneficiary' ? t('publicNotes') : t('internalNotes')}</CardTitle>
                {user?.role !== 'beneficiary' && (
                  <Button size="sm" onClick={() => setShowNoteModal(true)}>
                    <MessageSquare className="w-4 h-4 mr-2" />
                    {t('addNote')}
                  </Button>
                )}
              </CardHeader>
              <CardContent>
                {internalNotes.length > 0 ? (
                  <div className="space-y-4">
                    {internalNotes.map((note) => (
                      <div key={note.id} className="p-4 bg-secondary-50 rounded-lg border border-secondary-200">
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1">
                            <p className="text-secondary-700 whitespace-pre-wrap">{note.content}</p>
                            <div className="mt-2 flex items-center gap-3 text-xs text-secondary-500">
                              <span className="flex items-center gap-1">
                                <User className="w-3 h-3" />
                                {note.author?.full_name || note.author_id}
                              </span>
                              <span className="flex items-center gap-1">
                                <Clock className="w-3 h-3" />
                                {new Date(note.created_at).toLocaleString()}
                              </span>
                              <Badge variant="secondary" size="sm">{t('internal')}</Badge>
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-center text-secondary-500 py-8">{t('noNotes')}</p>
                )}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>{t('publicNotes')}</CardTitle>
            </CardHeader>
            <CardContent>
              {publicNotes.length > 0 ? (
                <div className="space-y-4">
                  {publicNotes.map((note) => (
                    <div key={note.id} className="p-4 bg-secondary-50 rounded-lg border border-secondary-200">
                      <p className="text-secondary-700 whitespace-pre-wrap">{note.content}</p>
                      <div className="mt-2 flex items-center gap-3 text-xs text-secondary-500">
                        <span className="flex items-center gap-1">
                          <User className="w-3 h-3" />
                          {note.author?.full_name || note.author_id}
                        </span>
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {new Date(note.created_at).toLocaleString()}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-center text-secondary-500 py-8">{t('noPublicNotes')}</p>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === 'info' && (
        <div className="space-y-6">
          {infoRequests.length > 0 ? (
            infoRequests.map((info) => (
              <Card key={info.id} className={info.is_satisfied ? 'border-green-200' : 'border-yellow-200'}>
                <CardHeader className={info.is_satisfied ? 'bg-green-50' : 'bg-yellow-50'}>
                  <CardTitle className="flex items-center justify-between">
                    <span>{info.field_name}</span>
                    <Badge variant={info.is_satisfied ? 'success' : 'warning'}>
                      {info.is_satisfied ? t('satisfied') : t('pending')}
                    </Badge>
                  </CardTitle>
                  <CardDescription>{info.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  {info.is_satisfied ? (
                    <div className="space-y-3">
                      <div className="p-4 bg-green-50 rounded-lg">
                        <p className="text-sm text-green-800 font-medium">{t('response')}:</p>
                        <p className="text-green-700 mt-1 whitespace-pre-wrap">{info.response}</p>
                        <p className="text-xs text-green-600 mt-2">{t('respondedAt')} {new Date(info.responded_at!).toLocaleString()}</p>
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <p className="text-secondary-600">{info.description_en || info.description}</p>
                      {user?.role === 'beneficiary' && (
                        <form onSubmit={(e) => { e.preventDefault(); respondToInfo.mutate({ infoId: info.id, response: (e.target as HTMLFormElement).elements.namedItem('response')!.value }); }}>
                          <div className="flex gap-3">
                            <Textarea
                              name="response"
                              placeholder={t('yourResponse')}
                              rows={3}
                              className="flex-1"
                            />
                            <Button type="submit" loading={respondToInfo.isPending}>
                              <Send className="w-4 h-4 mr-2" />
                              {t('submitResponse')}
                            </Button>
                          </div>
                        </form>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          ) : (
            <Card className="text-center py-12">
              <AlertCircle className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
              <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noInfoRequests')}</h3>
              <p className="text-secondary-500">{t('noInfoRequestsDescription')}</p>
            </Card>
          )}
        </div>
      )}

      {/* Note Modal */}
      {showNoteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowNoteModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('addNote')}</CardTitle>
            </CardHeader>
            <form onSubmit={(e) => { e.preventDefault(); addNote.mutate({ content: (e.target as HTMLFormElement).elements.namedItem('content')!.value, is_internal: true }); setShowNoteModal(false); } } className="p-6 space-y-4">
              <Textarea name="content" placeholder={t('noteContent')} rows={4} />
              <div className="flex items-center gap-3">
                <input type="checkbox" id="is_internal" defaultChecked className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" />
                <label htmlFor="is_internal" className="text-sm font-medium text-secondary-700">{t('internalNote')}</label>
              </div>
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowNoteModal(false)}>{t('cancel')}</Button>
                <Button type="submit" loading={addNote.isPending}>{t('addNote')}</Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Info Response Modal */}
      {respondingToInfo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setRespondingToInfo(null)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('respondToInfoRequest')}</CardTitle>
            </CardHeader>
            <CardContent className="p-6">
              <p className="text-secondary-600 mb-4">{respondingToInfo.description}</p>
              <form onSubmit={(e) => { e.preventDefault(); respondToInfo.mutate({ infoId: respondingToInfo.id, response: (e.target as HTMLFormElement).elements.namedItem('response')!.value }); setRespondingToInfo(null); } }>
                <Textarea name="response" placeholder={t('yourResponse')} rows={4} />
                <div className="flex gap-3 pt-4">
                  <Button variant="secondary" type="button" className="flex-1" onClick={() => setRespondingToInfo(null)}>{t('cancel')}</Button>
                  <Button type="submit" loading={respondToInfo.isPending}>{t('submitResponse')}</Button>
                </div>
              </form>
            </CardContent>
          </div>
        </div>
      )}
    </div>
  );
}