import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Plus, Edit2, FolderOpen, X, Upload, PauseCircle, Archive, ListChecks, Tag } from 'lucide-react';
import { api } from '../../services/api';
import type { Service, ServiceRequirement } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea, Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const serviceSchema = z.object({
  name: z.string().min(2, 'Name must be at least 2 characters'),
  name_en: z.string().optional(),
  description: z.string().optional(),
  description_en: z.string().optional(),
  category: z.string().min(1, 'Category is required'),
  department: z.string().optional(),
  coverage_area: z.string().optional(),
  eligibility_criteria: z.string().optional(),
  required_documents: z.string().optional(),
  published_conditions: z.string().optional(),
  contact_info: z.string().optional(),
  internal_notes: z.string().optional(),
  max_amount: z.number().optional(),
  duration_days: z.number().optional(),
  requires_approval: z.boolean(),
  availability: z.string(),
  service_code: z.string().optional(),
});
type ServiceForm = z.infer<typeof serviceSchema>;

const reqSchema = z.object({
  title: z.string().min(1, 'Title is required'),
  title_en: z.string().optional(),
  description: z.string().optional(),
  instructions: z.string().optional(),
  requirement_type: z.string(),
  is_required: z.boolean(),
  display_order: z.number(),
});
type ReqForm = z.infer<typeof reqSchema>;

const availabilityOptions = [
  { value: 'available', labelKey: 'available' },
  { value: 'limited', labelKey: 'limitedAvailability' },
  { value: 'temporarily_unavailable', labelKey: 'temporarilyUnavailable' },
  { value: 'unknown', labelKey: 'unknownAvailability' },
];

const statusVariant: Record<string, 'success' | 'warning' | 'danger' | 'secondary'> = {
  published: 'success',
  draft: 'secondary',
  suspended: 'warning',
  archived: 'danger',
};

const emptyService: ServiceForm = {
  name: '',
  name_en: '',
  description: '',
  description_en: '',
  category: '',
  department: '',
  coverage_area: '',
  eligibility_criteria: '',
  required_documents: '',
  published_conditions: '',
  contact_info: '',
  internal_notes: '',
  max_amount: undefined,
  duration_days: undefined,
  requires_approval: true,
  availability: 'unknown',
  service_code: '',
};

const emptyReq: ReqForm = {
  title: '',
  title_en: '',
  description: '',
  instructions: '',
  requirement_type: 'document',
  is_required: true,
  display_order: 0,
};

export default function OrgAdminServices() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const orgId = user?.organization_id ?? 1;

  const [showModal, setShowModal] = useState(false);
  const [editingService, setEditingService] = useState<Service | null>(null);
  const [reqService, setReqService] = useState<Service | null>(null);
  const [editingReq, setEditingReq] = useState<ServiceRequirement | null>(null);
  const [showReqForm, setShowReqForm] = useState(false);
  const [showCategoryModal, setShowCategoryModal] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const { data: services, isLoading } = useQuery({
    queryKey: ['org-services'],
    queryFn: () => api.listServices({ page: 1, page_size: 100 }),
  });

  const { data: categories } = useQuery({
    queryKey: ['service-categories'],
    queryFn: () => api.listServiceCategories(),
  });

  const { data: reqs } = useQuery({
    queryKey: ['service-requirements', reqService?.id],
    queryFn: () => api.listServiceRequirements(reqService!.id),
    enabled: !!reqService,
  });

  const form = useForm<ServiceForm>({ resolver: zodResolver(serviceSchema), defaultValues: emptyService });
  const reqForm = useForm<ReqForm>({ resolver: zodResolver(reqSchema), defaultValues: emptyReq });
  const catForm = useForm<{ name: string; name_en?: string }>({
    resolver: zodResolver(z.object({ name: z.string().min(1), name_en: z.string().optional() })),
    defaultValues: { name: '', name_en: '' },
  });

  const createService = useMutation({
    mutationFn: (data: ServiceForm) => api.createService({ ...data, organization_id: orgId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['org-services'] });
      setShowModal(false);
      setMessage({ type: 'success', text: t('serviceCreated') });
    },
    onError: (e: any) => setMessage({ type: 'error', text: e.response?.data?.detail || t('error') }),
  });

  const updateService = useMutation({
    mutationFn: ({ id, data }: { id: number; data: ServiceForm }) => api.patchService(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['org-services'] });
      setShowModal(false);
      setMessage({ type: 'success', text: t('serviceUpdated') });
    },
    onError: (e: any) => setMessage({ type: 'error', text: e.response?.data?.detail || t('error') }),
  });

  const lifecycle = useMutation({
    mutationFn: ({ id, action }: { id: number; action: 'publish' | 'suspend' | 'archive' }) => {
      if (action === 'publish') return api.publishService(id);
      if (action === 'suspend') return api.suspendService(id);
      return api.archiveService(id);
    },
    onSuccess: (_d, vars) => {
      queryClient.invalidateQueries({ queryKey: ['org-services'] });
      const key = vars.action === 'publish' ? 'servicePublished' : vars.action === 'suspend' ? 'serviceSuspended' : 'serviceArchived';
      setMessage({ type: 'success', text: t(key) });
    },
    onError: (e: any) => setMessage({ type: 'error', text: e.response?.data?.detail || t('error') }),
  });

  const createReq = useMutation({
    mutationFn: (data: ReqForm) => api.createServiceRequirement(reqService!.id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['service-requirements', reqService?.id] });
      setShowReqForm(false);
      setEditingReq(null);
      reqForm.reset(emptyReq);
      setMessage({ type: 'success', text: t('requirementSaved') });
    },
    onError: (e: any) => setMessage({ type: 'error', text: e.response?.data?.detail || t('error') }),
  });

  const updateReq = useMutation({
    mutationFn: ({ id, data }: { id: number; data: ReqForm }) => api.updateServiceRequirement(reqService!.id, id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['service-requirements', reqService?.id] });
      setShowReqForm(false);
      setEditingReq(null);
      reqForm.reset(emptyReq);
      setMessage({ type: 'success', text: t('requirementSaved') });
    },
    onError: (e: any) => setMessage({ type: 'error', text: e.response?.data?.detail || t('error') }),
  });

  const deactivateReq = useMutation({
    mutationFn: (id: number) => api.deactivateServiceRequirement(reqService!.id, id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['service-requirements', reqService?.id] }),
  });

  const createCategory = useMutation({
    mutationFn: (data: { name: string; name_en?: string }) => api.createServiceCategory(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['service-categories'] });
      catForm.reset({ name: '', name_en: '' });
      setMessage({ type: 'success', text: t('categoryAdded') });
    },
    onError: (e: any) => setMessage({ type: 'error', text: e.response?.data?.detail || t('error') }),
  });

  const openCreate = () => {
    setEditingService(null);
    form.reset({ ...emptyService, category: categories?.[0]?.name || '' });
    setShowModal(true);
  };

  const openEdit = (s: Service) => {
    setEditingService(s);
    form.reset({
      name: s.name,
      name_en: s.name_en || '',
      description: s.description || '',
      description_en: s.description_en || '',
      category: s.category,
      department: s.department || '',
      coverage_area: s.coverage_area || '',
      eligibility_criteria: s.eligibility_criteria || '',
      required_documents: s.required_documents || '',
      published_conditions: s.published_conditions || '',
      contact_info: s.contact_info || '',
      internal_notes: s.internal_notes || '',
      max_amount: s.max_amount ?? undefined,
      duration_days: s.duration_days ?? undefined,
      requires_approval: s.requires_approval,
      availability: s.availability || 'unknown',
      service_code: s.service_code || '',
    });
    setShowModal(true);
  };

  const openAddReq = () => {
    setEditingReq(null);
    reqForm.reset(emptyReq);
    setShowReqForm(true);
  };

  const openEditReq = (r: ServiceRequirement) => {
    setEditingReq(r);
    reqForm.reset({
      title: r.title,
      title_en: r.title_en || '',
      description: r.description || '',
      instructions: r.instructions || '',
      requirement_type: r.requirement_type,
      is_required: r.is_required,
      display_order: r.display_order,
    });
    setShowReqForm(true);
  };

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  const allServices = services?.items || [];
  const categoryOptions = Array.from(
    new Set([...(categories || []).map((c) => c.name), ...allServices.map((s) => s.category)])
  ).map((c) => ({ value: c, label: c }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('servicesManagement')}</h1>
          <p className="text-secondary-500">{t('servicesManagementDescription')}</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setShowCategoryModal(true)}>
            <Tag className="w-4 h-4 mr-2" />
            {t('manageCategories')}
          </Button>
          <Button onClick={openCreate}>
            <Plus className="w-4 h-4 mr-2" />
            {t('addService')}
          </Button>
        </div>
      </div>

      {message && (
        <div className={clsx('p-3 rounded-lg flex items-center gap-3 text-sm',
          message.type === 'success' ? 'bg-green-50 text-green-700 border border-green-200' : 'bg-red-50 text-red-700 border border-red-200')}>
          {message.text}
          <button className="mr-auto" onClick={() => setMessage(null)} aria-label={t('close')}><X className="w-4 h-4" /></button>
        </div>
      )}

      <Card>
        <CardContent className="p-0">
          {allServices.length > 0 ? (
            <div className="divide-y divide-secondary-200">
              {allServices.map((service) => (
                <div key={service.id} className="p-6 hover:bg-secondary-50">
                  <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
                    <div className="flex items-start gap-4 flex-1">
                      <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center flex-shrink-0">
                        <FolderOpen className="w-6 h-6 text-primary-600" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-3 flex-wrap">
                          <h3 className="font-semibold text-secondary-900 truncate">{service.name}</h3>
                          <Badge variant={statusVariant[service.status] || 'secondary'} size="sm">{t(service.status)}</Badge>
                          <Badge variant="info" size="sm">{t(availabilityOptions.find(a => a.value === service.availability)?.labelKey || 'unknownAvailability')}</Badge>
                        </div>
                        {service.name_en && <p className="text-sm text-secondary-500">{service.name_en}</p>}
                        <div className="mt-2 flex flex-wrap gap-2 text-xs text-secondary-500">
                          <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.category}</span>
                          {service.service_code && <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.service_code}</span>}
                          {service.department && <span>{service.department}</span>}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <Button variant="ghost" size="sm" onClick={() => { setReqService(service); setShowReqForm(false); }} aria-label={t('requirements')}>
                        <ListChecks className="w-4 h-4" />
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => openEdit(service)} aria-label={t('edit')}>
                        <Edit2 className="w-4 h-4" />
                      </Button>
                      {(service.status === 'draft' || service.status === 'suspended') && (
                        <Button variant="outline" size="sm" onClick={() => lifecycle.mutate({ id: service.id, action: 'publish' })} loading={lifecycle.isPending}>
                          <Upload className="w-4 h-4 mr-1" />{t('publish')}
                        </Button>
                      )}
                      {service.status === 'published' && (
                        <Button variant="outline" size="sm" onClick={() => lifecycle.mutate({ id: service.id, action: 'suspend' })} loading={lifecycle.isPending}>
                          <PauseCircle className="w-4 h-4 mr-1" />{t('suspend')}
                        </Button>
                      )}
                      {service.status !== 'archived' && (
                        <Button variant="ghost" size="sm" className="text-red-600 hover:bg-red-50" onClick={() => lifecycle.mutate({ id: service.id, action: 'archive' })} loading={lifecycle.isPending} aria-label={t('archive')}>
                          <Archive className="w-4 h-4" />
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-12">
              <FolderOpen className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
              <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noServices')}</h3>
              <Button onClick={openCreate}>
                <Plus className="w-4 h-4 mr-2" />
                {t('addFirstService')}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Service create/edit modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center p-4 border-b border-secondary-200">
              <h3 className="text-lg font-semibold text-secondary-900">{editingService ? t('editService') : t('addService')}</h3>
              <Button variant="ghost" size="sm" onClick={() => setShowModal(false)}><X className="w-5 h-5" /></Button>
            </div>
            <form onSubmit={form.handleSubmit((d) => editingService ? updateService.mutate({ id: editingService.id, data: d }) : createService.mutate(d))} className="p-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Input label={t('name')} {...form.register('name')} error={form.formState.errors.name?.message} />
                <Input label={t('nameEn')} {...form.register('name_en')} />
                <Input label={t('serviceCode')} {...form.register('service_code')} />
                <Select label={t('category')} options={categoryOptions} {...form.register('category')} error={form.formState.errors.category?.message} />
                <Input label={t('department')} {...form.register('department')} />
                <Input label={t('coverageArea')} {...form.register('coverage_area')} />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Textarea label={t('description')} rows={3} {...form.register('description')} />
                <Textarea label={t('descriptionEn')} rows={3} {...form.register('description_en')} />
              </div>
              <Textarea label={t('eligibilityCriteria')} rows={2} {...form.register('eligibility_criteria')} />
              <Textarea label={t('requiredDocuments')} rows={2} {...form.register('required_documents')} />
              <Textarea label={t('publishedConditions')} rows={2} {...form.register('published_conditions')} />
              <Textarea label={t('contactInformation')} rows={2} {...form.register('contact_info')} />
              <Textarea label={t('internalNotes')} rows={2} {...form.register('internal_notes')} />
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <Input label={t('maxAmount')} type="number" min="0" {...form.register('max_amount', { setValueAs: (v) => (v === '' || v === null ? undefined : Number(v)) })} />
                <Input label={t('durationDays')} type="number" min="1" {...form.register('duration_days', { setValueAs: (v) => (v === '' || v === null ? undefined : Number(v)) })} />
                <Select label={t('availability')} options={availabilityOptions.map(a => ({ value: a.value, label: t(a.labelKey) }))} {...form.register('availability')} />
              </div>
              <div className="flex items-center gap-3">
                <input type="checkbox" id="requires_approval" className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" {...form.register('requires_approval')} />
                <label htmlFor="requires_approval" className="text-sm font-medium text-secondary-700">{t('requiresApproval')}</label>
              </div>
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowModal(false)}>{t('cancel')}</Button>
                <Button type="submit" className="flex-1" loading={createService.isPending || updateService.isPending}>
                  {editingService ? t('update') : t('create')}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Requirements modal */}
      {reqService && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setReqService(null)}>
          <div className="bg-white rounded-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center p-4 border-b border-secondary-200">
              <h3 className="text-lg font-semibold text-secondary-900">{t('requirements')}: {reqService.name}</h3>
              <Button variant="ghost" size="sm" onClick={() => setReqService(null)}><X className="w-5 h-5" /></Button>
            </div>
            <div className="p-6 space-y-4">
              {!showReqForm && (
                <>
                  <ul className="space-y-2">
                    {(reqs || []).filter(r => r.is_active).map((r) => (
                      <li key={r.id} className="flex items-center justify-between gap-2 p-3 border border-secondary-200 rounded-lg">
                        <div className="min-w-0">
                          <p className="text-sm font-medium text-secondary-900 truncate">{r.title} <span className="text-xs text-secondary-500">({r.is_required ? t('required') : t('optional')})</span></p>
                          {r.description && <p className="text-xs text-secondary-500 truncate">{r.description}</p>}
                        </div>
                        <div className="flex gap-1">
                          <Button variant="ghost" size="sm" onClick={() => openEditReq(r)} aria-label={t('edit')}><Edit2 className="w-4 h-4" /></Button>
                          <Button variant="ghost" size="sm" className="text-red-600" onClick={() => deactivateReq.mutate(r.id)} aria-label={t('deactivate')}><X className="w-4 h-4" /></Button>
                        </div>
                      </li>
                    ))}
                    {(reqs || []).filter(r => r.is_active).length === 0 && <p className="text-sm text-secondary-500">{t('noRequirements')}</p>}
                  </ul>
                  <Button onClick={openAddReq}><Plus className="w-4 h-4 mr-2" />{t('addRequirement')}</Button>
                </>
              )}

              {showReqForm && (
                <form onSubmit={reqForm.handleSubmit((d) => editingReq ? updateReq.mutate({ id: editingReq.id, data: d }) : createReq.mutate(d))} className="space-y-4">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <Input label={t('requirementTitle')} {...reqForm.register('title')} error={reqForm.formState.errors.title?.message} />
                    <Input label={t('nameEn')} {...reqForm.register('title_en')} />
                    <Input label={t('requirementType')} {...reqForm.register('requirement_type')} />
                    <Input label={t('displayOrder')} type="number" {...reqForm.register('display_order', { setValueAs: (v) => Number(v) })} />
                  </div>
                  <Textarea label={t('description')} rows={2} {...reqForm.register('description')} />
                  <Textarea label={t('requirementInstructions')} rows={2} {...reqForm.register('instructions')} />
                  <div className="flex items-center gap-3">
                    <input type="checkbox" id="is_required" className="w-4 h-4 rounded border-secondary-300 text-primary-600" {...reqForm.register('is_required')} />
                    <label htmlFor="is_required" className="text-sm font-medium text-secondary-700">{t('required')}</label>
                  </div>
                  <div className="flex gap-3">
                    <Button variant="secondary" type="button" className="flex-1" onClick={() => { setShowReqForm(false); setEditingReq(null); }}>{t('cancel')}</Button>
                    <Button type="submit" className="flex-1" loading={createReq.isPending || updateReq.isPending}>{t('save')}</Button>
                  </div>
                </form>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Category management modal */}
      {showCategoryModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowCategoryModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-center p-4 border-b border-secondary-200">
              <h3 className="text-lg font-semibold text-secondary-900">{t('manageCategories')}</h3>
              <Button variant="ghost" size="sm" onClick={() => setShowCategoryModal(false)}><X className="w-5 h-5" /></Button>
            </div>
            <div className="p-6 space-y-4">
              <ul className="space-y-1 max-h-60 overflow-y-auto">
                {(categories || []).map((c) => (
                  <li key={c.id} className="text-sm text-secondary-700 py-1 border-b border-secondary-100">{c.name_en || c.name}</li>
                ))}
              </ul>
              <form onSubmit={catForm.handleSubmit((d) => createCategory.mutate(d))} className="space-y-3">
                <Input label={t('categoryName')} {...catForm.register('name')} error={catForm.formState.errors.name?.message} />
                <Input label={t('nameEn')} {...catForm.register('name_en')} />
                <Button type="submit" className="w-full" loading={createCategory.isPending}>
                  <Plus className="w-4 h-4 mr-2" />{t('addCategory')}
                </Button>
              </form>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}