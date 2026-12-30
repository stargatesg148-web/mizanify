import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useParams, Link } from 'react-router-dom';
import { z } from 'zod';
import { ArrowLeft, Eye, FileText, Clock, User, MessageSquare, AlertCircle, Send, Paperclip, Flag, UserPlus } from 'lucide-react';
import { api } from '../../services/api';
import type { AssistanceRequest, AdditionalInfoRequest, CaseNote } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent, CardDescription } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea, Select } from '../../components/ui/Input';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const noteSchema = z.object({
  content: z.string().min(1, 'Note cannot be empty'),
  is_internal: z.boolean(),
});

const infoRequestSchema = z.object({
  field_name: z.string().min(1, 'Field name is required'),
  description: z.string().min(1, 'Description is required'),
  description_en: z.string().optional(),
});

const statusUpdateSchema = z.object({
  status: z.string(),
  reason: z.string().optional(),
});

const assignWorkerSchema = z.object({
  assigned_worker_id: z.number().min(1, 'Worker is required'),
});

type NoteForm = z.infer<typeof noteSchema>;
type InfoRequestForm = z.infer<typeof infoRequestSchema>;
type StatusUpdateForm = z.infer<typeof statusUpdateSchema>;
type AssignWorkerForm = z.infer<typeof assignWorkerSchema>;

export default function CaseWorkerCaseDetail() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const requestId = parseInt(id || '0', 10);
  const [activeTab, setActiveTab] = useState<'details' | 'timeline' | 'notes' | 'info' | 'ai'>('details');
  const [showNoteModal, setShowNoteModal] = useState(false);
  const [showStatusModal, setShowStatusModal] = useState(false);
  const [showAssignModal, setShowAssignModal] = useState(false);
  const [showInfoModal, setShowInfoModal] = useState(false);
  const [respondingToInfo, setRespondingToInfo] = useState<AdditionalInfoRequest | null>(null);
  const [editingNote, setEditingNote] = useState<CaseNote | null>(null);
  const [editContent, setEditContent] = useState('');

  const { data: request, isLoading } = useQuery({
    queryKey: ['request-detail', requestId],
    queryFn: () => api.getRequest(requestId),
    enabled: !!requestId,
  });

  const { data: timeline } = useQuery({
    queryKey: ['request-timeline', requestId],
    queryFn: () => api.getCaseTimeline(requestId),
    enabled: !!requestId,
  });

  const { data: workers } = useQuery({
    queryKey: ['workers'],
    queryFn: () => api.listUsers({ role: 'case_worker', page_size: 100 }),
  });

  const updateStatus = useMutation({
    mutationFn: (data: StatusUpdateForm) => api.updateRequestStatus(requestId, data.status as AssistanceRequest['status'], data.reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      setShowStatusModal(false);
    },
  });

  const assignWorker = useMutation({
    mutationFn: (data: AssignWorkerForm) => api.assignRequest(requestId, data.assigned_worker_id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      setShowAssignModal(false);
    },
  });

  const addNote = useMutation({
    mutationFn: (data: NoteForm) => api.addCaseNote(requestId, data.content, data.is_internal),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      queryClient.invalidateQueries({ queryKey: ['request-timeline', requestId] });
      setShowNoteModal(false);
    },
  });

  const updateNote = useMutation({
    mutationFn: ({ noteId, content }: { noteId: number; content: string }) => api.editCaseNote(requestId, noteId, { content }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      queryClient.invalidateQueries({ queryKey: ['request-timeline', requestId] });
      setEditingNote(null);
      setEditContent('');
    },
  });

  const openEditNote = (note: CaseNote) => {
    setEditingNote(note);
    setEditContent(note.content);
  };

  const requestInfo = useMutation({
    mutationFn: (data: InfoRequestForm) => api.requestAdditionalInfo(requestId, data.field_name, data.description, data.description_en),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      setShowInfoModal(false);
    },
  });

  const respondToInfo = useMutation({
    mutationFn: ({ infoId, response }: { infoId: number; response: string }) => api.respondAdditionalInfo(infoId, response),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] });
      setRespondingToInfo(null);
    },
  });

  const analyzeRequest = useMutation({
    mutationFn: () => api.analyzeRequest(requestId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['request-detail', requestId] }),
  });

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  if (!request) {
    return (
      <div className="text-center py-12">
        <FileText className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
        <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('requestNotFound')}</h3>
        <Link to="/worker/cases">
          <Button>{t('backToCases')}</Button>
        </Link>
      </div>
    );
  }

  const isWorker = ['case_worker', 'supervisor'].includes(user?.role || '');
  const isSupervisor = ['supervisor', 'org_admin', 'platform_admin'].includes(user?.role || '');
  const canEdit = isWorker && request.status !== 'closed' && request.status !== 'cancelled';

  const caseNotes = request.case_notes || [];
  const infoRequests = request.additional_info_requests || [];

  const internalNotes = caseNotes.filter(n => n.is_internal);
  const publicNotes = caseNotes.filter(n => !n.is_internal);

  const validTransitions: Record<string, string[]> = {
    draft: ['submitted', 'cancelled'],
    submitted: ['under_verification', 'cancelled'],
    under_verification: ['additional_info_required', 'under_human_review', 'cancelled'],
    additional_info_required: ['under_verification', 'cancelled'],
    under_human_review: ['in_follow_up', 'closed', 'cancelled'],
    in_follow_up: ['closed', 'cancelled'],
    closed: [],
    cancelled: [],
  };

  const availableTransitions = validTransitions[request.status] || [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link to="/worker/cases">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="w-4 h-4 mr-1" />
            {t('backToCases')}
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('caseDetails')}</h1>
          <p className="text-secondary-500">{request.request_number} • {request.service?.name}</p>
        </div>
        <div className="flex-1" />
        <div className="flex items-center gap-3">
          <StatusBadge status={request.status} />
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-secondary-200">
        <nav className="flex gap-4" aria-label="Case tabs">
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'details' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('details')}>
            <Eye className="w-4 h-4 inline mr-1" /> {t('details')}
          </button>
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'timeline' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('timeline')}>
            <Clock className="w-4 h-4 inline mr-1" /> {t('timeline')}
          </button>
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'notes' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('notes')}>
            <MessageSquare className="w-4 h-4 inline mr-1" /> {t('notes')} {internalNotes.length > 0 && <span className="ml-1 px-1.5 py-0.5 text-xs bg-primary-100 text-primary-600 rounded">{internalNotes.length}</span>}
          </button>
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'info' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('info')}>
            <AlertCircle className="w-4 h-4 inline mr-1" /> {t('additionalInfo')} {infoRequests.filter(i => !i.is_satisfied).length > 0 && <span className="ml-1 px-1.5 py-0.5 text-xs bg-red-100 text-red-600 rounded">{infoRequests.filter(i => !i.is_satisfied).length}</span>}
          </button>
          <button className={clsx('pb-3 px-1 border-b-2 font-medium text-sm', activeTab === 'ai' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')} onClick={() => setActiveTab('ai')}>
            <Paperclip className="w-4 h-4 inline mr-1" /> {t('aiAnalysis')}
          </button>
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
                  <Button variant="outline" size="sm" onClick={() => analyzeRequest.mutate()} loading={analyzeRequest.isPending} className="mt-4">
                    {t('reanalyze')}
                  </Button>
                </CardContent>
              </Card>
            )}
          </div>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>{t('caseActions')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {canEdit && availableTransitions.length > 0 && (
                  <Button variant="outline" className="w-full justify-start" onClick={() => setShowStatusModal(true)}>
                    <Flag className="w-4 h-4 mr-2" />
                    {t('updateStatus')}
                  </Button>
                )}
                {isSupervisor && (
                  <Button variant="outline" className="w-full justify-start" onClick={() => setShowAssignModal(true)}>
                    <UserPlus className="w-4 h-4 mr-2" />
                    {t('assignWorker')}
                  </Button>
                )}
                <Button variant="outline" className="w-full justify-start" onClick={() => setShowNoteModal(true)}>
                  <MessageSquare className="w-4 h-4 mr-2" />
                  {t('addInternalNote')}
                </Button>
                <Button variant="outline" className="w-full justify-start" onClick={() => setShowInfoModal(true)}>
                  <AlertCircle className="w-4 h-4 mr-2" />
                  {t('requestAdditionalInfo')}
                </Button>
              </CardContent>
            </Card>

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
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('householdSize')}</dt>
                    <dd>{request.beneficiary?.beneficiary_profile?.household_size || '-'}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('monthlyIncome')}</dt>
                    <dd>{request.beneficiary?.beneficiary_profile?.monthly_income ? request.beneficiary.beneficiary_profile.monthly_income.toLocaleString() : '-'}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('housingType')}</dt>
                    <dd>{request.beneficiary?.beneficiary_profile?.housing_type || '-'}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-secondary-500">{t('hasDisability')}</dt>
                    <dd>{request.beneficiary?.beneficiary_profile?.has_disability ? t('yes') : t('no')}</dd>
                  </div>
                </dl>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {activeTab === 'timeline' && (
        <Card>
          <CardContent>
            <div className="space-y-6">
              {timeline && timeline.length > 0 ? (
                timeline.map((event, index) => (
                  <div key={`${event.type}-${index}`} className="flex gap-4 relative">
                    <div className="flex flex-col items-center">
                      <div className={clsx('w-3 h-3 rounded-full border-2 border-white z-10', index === 0 ? 'bg-primary-600' : 'bg-secondary-300')} />
                      {index < timeline.length - 1 && <div className="w-0.5 h-full bg-secondary-200" />}
                    </div>
                    <div className="flex-1 p-4 bg-secondary-50 rounded-lg">
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-secondary-900 text-sm">{event.title}</span>
                        <span className="text-sm text-secondary-500">{new Date(event.at).toLocaleString()}</span>
                      </div>
                      {event.detail && <p className="mt-1 text-sm text-secondary-600 whitespace-pre-wrap">{event.detail}</p>}
                      <div className="mt-1 flex items-center gap-2 text-xs text-secondary-400">
                        <span>{t('changedBy')} {event.actor_id ?? '-'}</span>
                        {event.is_internal && <Badge variant="secondary" size="sm">{t('internal')}</Badge>}
                      </div>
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
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>{t('internalNotes')}</CardTitle>
              <Button size="sm" onClick={() => setShowNoteModal(true)}>
                <MessageSquare className="w-4 h-4 mr-2" />
                {t('addNote')}
              </Button>
            </CardHeader>
            <CardContent>
              {internalNotes.length > 0 ? (
                <div className="space-y-4">
                  {internalNotes.map((note) => (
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
                        <Badge variant="secondary" size="sm">{t('internal')}</Badge>
                        <button onClick={() => openEditNote(note)} className="mr-auto text-primary-600 hover:underline">{t('edit')}</button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-center text-secondary-500 py-8">{t('noInternalNotes')}</p>
              )}
            </CardContent>
          </Card>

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
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>{t('additionalInfoRequests')}</CardTitle>
              <Button size="sm" onClick={() => setShowInfoModal(true)}>
                <AlertCircle className="w-4 h-4 mr-2" />
                {t('requestInfo')}
              </Button>
            </CardHeader>
            <CardContent>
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
                          <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); respondToInfo.mutate({ infoId: info.id, response: String(fd.get('response') ?? '') }); }}>
                            <div className="flex gap-3">
                              <Textarea name="response" placeholder={t('yourResponse')} rows={3} className="flex-1" />
                              <Button type="submit" loading={respondToInfo.isPending}>
                                <Send className="w-4 h-4 mr-2" />
                                {t('submitResponse')}
                              </Button>
                            </div>
                          </form>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ))
              ) : (
                <p className="text-center text-secondary-500 py-8">{t('noInfoRequests')}</p>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === 'ai' && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Paperclip className="w-5 h-5 text-primary-600" />
              {t('aiAnalysis')}
            </CardTitle>
            <CardDescription>{t('aiAnalysisDescription')}</CardDescription>
          </CardHeader>
          <CardContent>
            {request.ai_summary ? (
              <div className="space-y-6">
                <div>
                  <h4 className="font-medium text-secondary-900 mb-2">{t('aiSummary')}</h4>
                  <p className="text-secondary-700">{request.ai_summary}</p>
                </div>
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="p-4 bg-secondary-50 rounded-lg">
                    <p className="text-sm text-secondary-500 mb-1">{t('aiPriority')}</p>
                    <p className="text-2xl font-bold text-primary-600">{request.ai_priority}/100</p>
                  </div>
                  <div className="p-4 bg-secondary-50 rounded-lg">
                    <p className="text-sm text-secondary-500 mb-1">{t('aiUncertainty')}</p>
                    <p className="text-2xl font-bold text-yellow-600">{request.ai_uncertainty}%</p>
                  </div>
                  <div className="p-4 bg-secondary-50 rounded-lg">
                    <p className="text-sm text-secondary-500 mb-1">{t('modelUsed')}</p>
                    <p className="font-medium text-secondary-900">{request.ai_flags || 'N/A'}</p>
                  </div>
                </div>
                <Button variant="outline" onClick={() => analyzeRequest.mutate()} loading={analyzeRequest.isPending}>
                  {t('reanalyze')}
                </Button>
              </div>
            ) : (
              <div className="text-center py-12">
                <Paperclip className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
                <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noAIAnalysis')}</h3>
                <p className="text-secondary-500 mb-4">{t('noAIAnalysisDescription')}</p>
                <Button onClick={() => analyzeRequest.mutate()} loading={analyzeRequest.isPending}>
                  <Paperclip className="w-4 h-4 mr-2" />
                  {t('runAnalysis')}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Modals */}
      {showNoteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowNoteModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('addInternalNote')}</CardTitle>
            </CardHeader>
            <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); addNote.mutate({ content: String(fd.get('content') ?? ''), is_internal: true }); setShowNoteModal(false); } } className="p-6 space-y-4">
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

      {showStatusModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowStatusModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('updateStatus')}</CardTitle>
            </CardHeader>
            <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); updateStatus.mutate({ status: String(fd.get('status') ?? ''), reason: String(fd.get('reason') ?? '') || undefined }); setShowStatusModal(false); } } className="p-6 space-y-4">
              <Select
                name="status"
                label={t('newStatus')}
                options={availableTransitions.map(s => ({ value: s, label: t(s) }))}
                required
              />
              <Textarea name="reason" label={t('reason')} placeholder={t('reasonPlaceholder')} rows={3} />
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowStatusModal(false)}>{t('cancel')}</Button>
                <Button type="submit" loading={updateStatus.isPending}>{t('updateStatus')}</Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showAssignModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowAssignModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('assignWorker')}</CardTitle>
            </CardHeader>
            <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); assignWorker.mutate({ assigned_worker_id: parseInt(String(fd.get('worker') ?? '0'), 10) }); setShowAssignModal(false); } } className="p-6 space-y-4">
              <Select
                name="worker"
                label={t('selectWorker')}
                options={(workers?.items || []).map(w => ({ value: w.id.toString(), label: w.full_name }))}
                required
              />
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowAssignModal(false)}>{t('cancel')}</Button>
                <Button type="submit" loading={assignWorker.isPending}>{t('assign')}</Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showInfoModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowInfoModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('requestAdditionalInfo')}</CardTitle>
            </CardHeader>
            <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); requestInfo.mutate({ field_name: String(fd.get('field_name') ?? ''), description: String(fd.get('description') ?? ''), description_en: String(fd.get('description_en') ?? '') || undefined }); setShowInfoModal(false); } } className="p-6 space-y-4">
              <Input name="field_name" label={t('fieldName')} placeholder={t('fieldNamePlaceholder')} required />
              <Textarea name="description" label={t('description')} placeholder={t('descriptionPlaceholder')} rows={3} required />
              <Textarea name="description_en" label={t('descriptionEn')} placeholder={t('descriptionPlaceholderEn')} rows={3} />
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowInfoModal(false)}>{t('cancel')}</Button>
                <Button type="submit" loading={requestInfo.isPending}>{t('requestInfo')}</Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {editingNote && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setEditingNote(null)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('editNote')}</CardTitle>
            </CardHeader>
            <div className="p-6 space-y-4">
              <Textarea label={t('noteContent')} value={editContent} onChange={(e) => setEditContent(e.target.value)} rows={4} />
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" className="flex-1" onClick={() => setEditingNote(null)}>{t('cancel')}</Button>
                <Button className="flex-1" loading={updateNote.isPending} onClick={() => updateNote.mutate({ noteId: editingNote.id, content: editContent })}>{t('save')}</Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {respondingToInfo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setRespondingToInfo(null)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{t('respondToInfoRequest')}</CardTitle>
            </CardHeader>
            <CardContent className="p-6">
              <p className="text-secondary-600 mb-4">{respondingToInfo.description}</p>
              <form onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); respondToInfo.mutate({ infoId: respondingToInfo.id, response: String(fd.get('response') ?? '') }); setRespondingToInfo(null); }}>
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