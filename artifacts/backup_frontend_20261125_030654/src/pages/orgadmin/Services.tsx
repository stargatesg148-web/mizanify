import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Plus, Edit2, Trash2, FolderOpen, Search, Filter, ChevronDown, Save, X, ToggleLeft, ToggleRight } from 'lucide-react';
import { api, Service } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Textarea } from '../../components/ui/Input';
import { Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

const serviceSchema = z.object({
  name: z.string().min(2, 'Name must be at least 2 characters'),
  name_en: z.string().optional(),
  description: z.string().optional(),
  description_en: z.string().optional(),
  category: z.string().min(1, 'Category is required'),
  eligibility_criteria: z.string().optional(),
  required_documents: z.string().optional(),
  max_amount: z.number().optional(),
  duration_days: z.number().optional(),
  requires_approval: z.boolean(),
  organization_id: z.number(),
});

type ServiceForm = z.infer<typeof serviceSchema>;

export default function OrgAdminServices() {
  const { t } = useLanguage();
  const queryClient = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editingService, setEditingService] = useState<Service | null>(null);

  const { data: services, isLoading, refetch } = useQuery({
    queryKey: ['org-services'],
    queryFn: () => api.listServices({ is_active: undefined }),
  });

  const form = useForm<ServiceForm>({
    resolver: zodResolver(serviceSchema),
    defaultValues: {
      name: '',
      name_en: '',
      description: '',
      description_en: '',
      category: '',
      eligibility_criteria: '',
      required_documents: '',
      max_amount: undefined,
      duration_days: undefined,
      requires_approval: true,
      organization_id: 1, // TODO: get from context
    },
  });

  const createService = useMutation({
    mutationFn: (data: ServiceForm) => api.createService(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['org-services'] });
      setShowModal(false);
      form.reset({ requires_approval: true, organization_id: 1 });
    },
  });

  const updateService = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<ServiceForm> }) => api.updateService(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['org-services'] });
      setShowModal(false);
      setEditingService(null);
      form.reset({ requires_approval: true, organization_id: 1 });
    },
  });

  const deleteService = useMutation({
    mutationFn: (id: number) => api.updateService(id, { is_active: false }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['org-services'] }),
  });

  const toggleActive = useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) => api.updateService(id, { is_active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['org-services'] }),
  });

  const openCreateModal = () => {
    setEditingService(null);
    form.reset({ requires_approval: true, organization_id: 1 });
    setShowModal(true);
  };

  const openEditModal = (service: Service) => {
    setEditingService(service);
    form.reset({
      name: service.name,
      name_en: service.name_en || '',
      description: service.description || '',
      description_en: service.description_en || '',
      category: service.category,
      eligibility_criteria: service.eligibility_criteria || '',
      required_documents: service.required_documents || '',
      max_amount: service.max_amount,
      duration_days: service.duration_days,
      requires_approval: service.requires_approval,
      organization_id: service.organization_id,
    });
    setShowModal(true);
  };

  const handleSubmit = (data: ServiceForm) => {
    if (editingService) {
      updateService.mutate({ id: editingService.id, data });
    } else {
      createService.mutate(data);
    }
  };

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  const allServices = services || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('servicesManagement')}</h1>
          <p className="text-secondary-500">{t('servicesManagementDescription')}</p>
        </div>
        <Button onClick={openCreateModal}>
          <Plus className="w-4 h-4 mr-2" />
          {t('addService')}
        </Button>
      </div>

      {/* Services Grid */}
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
                        <div className="flex items-center gap-3">
                          <h3 className="font-semibold text-secondary-900 truncate">{service.name}</h3>
                          <Badge variant={service.is_active ? 'success' : 'secondary'} size="sm">
                            {service.is_active ? t('active') : t('inactive')}
                          </Badge>
                        </div>
                        {service.name_en && <p className="text-sm text-secondary-500">{service.name_en}</p>}
                        <p className="text-sm text-secondary-600 mt-1 line-clamp-2">{service.description || t('noDescription')}</p>
                        <div className="mt-2 flex flex-wrap gap-2 text-xs text-secondary-500">
                          <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.category}</span>
                          {service.max_amount && <span>{t('maxAmount')}: {service.max_amount.toLocaleString()}</span>}
                          {service.duration_days && <span>{t('duration')}: {service.duration_days} {t('days')}</span>}
                          <span className={service.requires_approval ? 'text-blue-600' : 'text-green-600'}>
                            {service.requires_approval ? t('requiresApproval') : t('autoApproval')}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="relative">
                        <input
                          type="checkbox"
                          id={`service-${service.id}`}
                          checked={service.is_active}
                          onChange={(e) => toggleActive.mutate({ id: service.id, is_active: e.target.checked })}
                          disabled={toggleActive.isPending}
                          className="sr-only peer"
                        />
                        <label htmlFor={`service-${service.id}`} className="w-11 h-6 bg-secondary-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary-600" />
                      </div>
                      <Button variant="ghost" size="sm" onClick={() => openEditModal(service)} aria-label={t('edit')}>
                        <Edit2 className="w-4 h-4" />
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => deleteService.mutate(service.id)} className="text-red-600 hover:bg-red-50" aria-label={t('deactivate')}>
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-12">
              <FolderOpen className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
              <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noServices')}</h3>
              <p className="text-secondary-500 mb-4">{t('noServicesDescription')}</p>
              <Button onClick={openCreateModal}>
                <Plus className="w-4 h-4 mr-2" />
                {t('addFirstService')}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200 flex justify-between items-center">
              <CardTitle>{editingService ? t('editService') : t('addService')}</CardTitle>
              <Button variant="ghost" size="sm" onClick={() => setShowModal(false)}>
                <X className="w-5 h-5" />
              </Button>
            </CardHeader>
            <form onSubmit={form.handleSubmit(handleSubmit)} className="p-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Input label={t('name')} {...form.register('name')} error={form.formState.errors.name?.message} />
                <Input label={t('nameEn')} {...form.register('name_en')} />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Textarea label={t('description')} {...form.register('description')} rows={3} />
                <Textarea label={t('descriptionEn')} {...form.register('description_en')} rows={3} />
              </div>
              <Input label={t('category')} {...form.register('category')} error={form.formState.errors.category?.message} />
              <Textarea label={t('eligibilityCriteria')} {...form.register('eligibility_criteria')} rows={3} />
              <Textarea label={t('requiredDocuments')} {...form.register('required_documents')} rows={3} />
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Input label={t('maxAmount')} type="number" min="0" {...form.register('max_amount', { valueAsNumber: true })} />
                <Input label={t('durationDays')} type="number" min="1" {...form.register('duration_days', { valueAsNumber: true })} />
              </div>
              <div className="flex items-center gap-3">
                <input type="checkbox" id="requires_approval" className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" {...form.register('requires_approval')} />
                <label htmlFor="requires_approval" className="text-sm font-medium text-secondary-700">{t('requiresApproval')}</label>
              </div>
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => { setShowModal(false); setEditingService(null); }}>
                  {t('cancel')}
                </Button>
                <Button type="submit" loading={createService.isPending || updateService.isPending}>
                  {editingService ? t('update') : t('create')}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}