import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useNavigate, useLocation } from 'react-router-dom';
import { Save, Send, ArrowLeft, FileText, AlertCircle } from 'lucide-react';
import { api } from '../../services/api';
import type { Service } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea } from '../../components/ui/Input';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

const requestSchema = z.object({
  service_id: z.number().min(1, 'Service is required'),
  need_description: z.string().min(50, 'Description must be at least 50 characters'),
  need_description_en: z.string().optional(),
  additional_info: z.string().optional(),
});

type RequestForm = z.infer<typeof requestSchema>;

export default function BeneficiaryNewRequest() {
  const { t } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();
  const [selectedService, setSelectedService] = useState<Service | null>(null);
  const [step, setStep] = useState(1);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const { data: services } = useQuery({
    queryKey: ['services'],
    queryFn: () => api.listServices({ is_active: true }),
  });

  const form = useForm<RequestForm>({
    resolver: zodResolver(requestSchema),
    defaultValues: {
      service_id: 0,
      need_description: '',
      need_description_en: '',
      additional_info: '',
    },
  });

  const [draftId, setDraftId] = useState<number | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string | null>(() => {
    try {
      const uid = localStorage.getItem('mizanify_user_id') || 'anon';
      return localStorage.getItem(`mizanify_idempotency_${uid}`) || null;
    } catch {
      return null;
    }
  });

  const getIdempotencyKey = () => {
    if (!idempotencyKey) {
      const key = crypto.randomUUID();
      setIdempotencyKey(key);
      try {
        const uid = localStorage.getItem('mizanify_user_id') || 'anon';
        localStorage.setItem(`mizanify_idempotency_${uid}`, key);
      } catch {
        // ignore storage errors
      }
      return key;
    }
    return idempotencyKey;
  };

  const clearIdempotencyKey = () => {
    setIdempotencyKey(null);
    setDraftId(null);
    try {
      const uid = localStorage.getItem('mizanify_user_id') || 'anon';
      localStorage.removeItem(`mizanify_idempotency_${uid}`);
    } catch {
      // ignore
    }
  };

  const createRequest = useMutation({
    mutationFn: (data: RequestForm) => api.createRequest({ ...data, idempotency_key: getIdempotencyKey() }),
    onSuccess: (response) => {
      setDraftId(response.id);
      queryClient.invalidateQueries({ queryKey: ['my-requests'] });
      setMessage({ type: 'success', text: t('requestCreated') });
    },
    onError: (error: any) => {
      setMessage({ type: 'error', text: error.response?.data?.detail || t('error') });
    },
  });

  const submitRequestMutation = useMutation({
    mutationFn: async (data: RequestForm) => {
      const key = getIdempotencyKey();
      let id = draftId;
      if (!id) {
        const created = await api.createRequest({ ...data, idempotency_key: key });
        id = created.id;
        setDraftId(id);
      }
      return api.submitRequest(id);
    },
    onSuccess: (response) => {
      clearIdempotencyKey();
      queryClient.invalidateQueries({ queryKey: ['my-requests'] });
      setMessage({ type: 'success', text: t('requestSubmitted') });
      setTimeout(() => {
        navigate(`/requests/${response.id}`);
      }, 1500);
    },
    onError: (error: any) => {
      setMessage({ type: 'error', text: error.response?.data?.detail || t('error') });
    },
  });

  useEffect(() => {
    const state = location.state as { serviceId?: number } | null;
    if (state?.serviceId && services) {
      const service = services.items.find(s => s.id === state.serviceId);
      if (service) {
        setSelectedService(service);
        form.setValue('service_id', service.id);
        setStep(2);
      }
    }
  }, [services, location.state]);

  const activeServices = services?.items.filter(s => s.is_active) || [];

  if (step === 1) {
    return (
      <div className="space-y-6 max-w-3xl">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate(-1)}>
            <ArrowLeft className="w-4 h-4 mr-1" />
            {t('back')}
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-secondary-900">{t('newRequest')}</h1>
            <p className="text-secondary-500">{t('selectServiceDescription')}</p>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {activeServices.map((service) => (
            <Card
              key={service.id}
              className={clsx('cursor-pointer hover:shadow-md transition-shadow', selectedService?.id === service.id ? 'ring-2 ring-primary-500 bg-primary-50' : '')}
              onClick={() => {
                setSelectedService(service);
                form.setValue('service_id', service.id);
                setStep(2);
              }}
            >
              <CardContent className="p-6">
                <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center mb-4">
                  <FileText className="w-6 h-6 text-primary-600" />
                </div>
                <h3 className="font-semibold text-secondary-900 mb-1">{service.name}</h3>
                {service.name_en && <p className="text-sm text-secondary-500 mb-2">{service.name_en}</p>}
                {service.description && <p className="text-sm text-secondary-600 line-clamp-2">{service.description}</p>}
                <div className="mt-3 flex items-center gap-2 text-xs text-secondary-500">
                  <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.category}</span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  const service = selectedService;

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center gap-4">
        <Button variant="ghost" size="sm" onClick={() => { setSelectedService(null); setStep(1); }}>
          <ArrowLeft className="w-4 h-4 mr-1" />
          {t('back')}
        </Button>
        <div className="flex-1">
          <h1 className="text-2xl font-bold text-secondary-900">{t('newRequest')}</h1>
          <p className="text-secondary-500">{service?.name}</p>
        </div>
      </div>

      {message && (
        <div className={clsx(
          'p-4 rounded-lg flex items-center gap-3',
          message.type === 'success' ? 'bg-green-50 text-green-700 border border-green-200' : 'bg-red-50 text-red-700 border border-red-200'
        )}>
          {message.type === 'success' ? <FileText className="w-5 h-5" /> : <AlertCircle className="w-5 h-5" />}
          <span>{message.text}</span>
        </div>
      )}

      <Card>
        <CardContent className="p-6">
          <form onSubmit={form.handleSubmit((data) => {
            submitRequestMutation.mutate(data);
          })} className="space-y-6">
            <Input
              label={t('serviceType')}
              defaultValue={service?.name}
              disabled
            />

            <Textarea
              label={t('needDescription')}
              placeholder={t('needDescriptionPlaceholder')}
              rows={6}
              {...form.register('need_description')}
              error={form.formState.errors.need_description?.message}
            />

            <Textarea
              label={t('needDescriptionEn')}
              placeholder={t('needDescriptionPlaceholderEn')}
              rows={4}
              {...form.register('need_description_en')}
            />

            <Textarea
              label={t('additionalInfo')}
              placeholder={t('additionalInfoPlaceholder')}
              rows={4}
              {...form.register('additional_info')}
            />

            {service?.required_documents && (
              <div className="p-4 bg-secondary-50 rounded-lg">
                <h4 className="font-medium text-secondary-900 mb-2">{t('requiredDocuments')}</h4>
                <p className="text-sm text-secondary-600">{service.required_documents}</p>
              </div>
            )}

            {service?.eligibility_criteria && (
              <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
                <h4 className="font-medium text-blue-900 mb-2 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4" />
                  {t('eligibilityCriteria')}
                </h4>
                <p className="text-sm text-blue-800">{service.eligibility_criteria}</p>
              </div>
            )}

            <div className="flex gap-3 pt-4 border-t border-secondary-200">
              <Button
                type="button"
                variant="secondary"
                onClick={() => createRequest.mutate(form.getValues())}
                loading={createRequest.isPending}
                disabled={createRequest.isPending || submitRequestMutation.isPending}
              >
                <Save className="w-4 h-4 mr-2" />
                {t('saveDraft')}
              </Button>
              <Button
                type="submit"
                loading={submitRequestMutation.isPending}
                disabled={createRequest.isPending || submitRequestMutation.isPending}
              >
                <Send className="w-4 h-4 mr-2" />
                {t('submitRequest')}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}