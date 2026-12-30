import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Home, Save, AlertCircle, CheckCircle, Users, MapPin } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea, Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const householdSchema = z.object({
  contact_phone: z.string().optional(),
  contact_email: z
    .string()
    .refine((v) => !v || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v), 'Invalid email address')
    .optional(),
  address: z.string().optional(),
  city: z.string().optional(),
  district: z.string().optional(),
  household_size: z.number().min(1, 'Minimum is 1').max(50, 'Maximum is 50').optional(),
  housing_type: z.string().optional(),
  housing_status: z.string().optional(),
  living_conditions: z.string().optional(),
  information_status: z.string(),
});

type HouseholdForm = z.infer<typeof householdSchema>;

const informationStatusOptions = [
  { value: 'unknown', labelKey: 'unknown' },
  { value: 'not_provided', labelKey: 'notProvided' },
  { value: 'not_applicable', labelKey: 'notApplicable' },
  { value: 'confirmed', labelKey: 'confirmed' },
];

export default function BeneficiaryHousehold() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const { data: household, isLoading, error } = useQuery({
    queryKey: ['household'],
    queryFn: () => api.getMyHousehold(),
  });

  const form = useForm<HouseholdForm>({
    resolver: zodResolver(householdSchema),
    defaultValues: {
      contact_phone: '',
      contact_email: '',
      address: '',
      city: '',
      district: '',
      household_size: undefined,
      housing_type: '',
      housing_status: '',
      living_conditions: '',
      information_status: 'not_provided',
    },
  });

  useEffect(() => {
    if (household) {
      form.reset({
        contact_phone: household.contact_phone || '',
        contact_email: household.contact_email || '',
        address: household.address || '',
        city: household.city || '',
        district: household.district || '',
        household_size: household.household_size ?? undefined,
        housing_type: household.housing_type || '',
        housing_status: household.housing_status || '',
        living_conditions: household.living_conditions || '',
        information_status: household.information_status || 'not_provided',
      });
    }
  }, [household, form]);

  const updateHousehold = useMutation({
    mutationFn: (data: HouseholdForm) => api.updateHousehold(household!.id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['household'] });
      setMessage({ type: 'success', text: t('profileUpdated') });
    },
    onError: (err: any) => {
      setMessage({ type: 'error', text: err.response?.data?.detail || t('error') });
    },
  });

  const onSubmit = (data: HouseholdForm) => {
    updateHousehold.mutate(data);
  };

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  if (error) {
    const status = (error as any)?.response?.status;
    if (status === 403) {
      return (
        <div className="min-h-[50vh] flex items-center justify-center">
          <div className="text-center">
            <AlertCircle className="w-12 h-12 mx-auto text-red-400 mb-4" />
            <h1 className="text-2xl font-bold text-secondary-900 mb-2">{t('accessDenied')}</h1>
            <p className="text-secondary-600">{t('insufficientPermissions')}</p>
          </div>
        </div>
      );
    }
    return (
      <div className="p-4 rounded-lg bg-red-50 text-red-700 border border-red-200 flex items-center gap-3">
        <AlertCircle className="w-5 h-5" />
        <span>{t('householdLoadError')}</span>
      </div>
    );
  }

  if (!household) {
    return (
      <Card className="text-center py-12">
        <Home className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
        <h3 className="text-lg font-medium text-secondary-900">{t('noHousehold')}</h3>
      </Card>
    );
  }

  const housingTypeOptions = [
    { value: '', label: t('housingType') },
    { value: 'owned', label: t('owned') },
    { value: 'rented', label: t('rented') },
    { value: 'shared', label: t('shared') },
    { value: 'temporary', label: t('temporary') },
    { value: 'other', label: t('other') },
  ];

  const housingStatusOptions = [
    { value: '', label: t('housingStatus') },
    { value: 'stable', label: t('stable') },
    { value: 'temporary', label: t('temporary') },
    { value: 'at_risk', label: t('atRisk') },
    { value: 'homeless', label: t('homeless') },
  ];

  const activeMembers = household.members.filter((m) => m.member_status === 'active');

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <div className="w-16 h-16 rounded-full bg-primary-100 flex items-center justify-center">
          <Home className="w-8 h-8 text-primary-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('householdProfile')}</h1>
          <p className="text-secondary-500">{t('householdDescription')}</p>
        </div>
      </div>

      {message && (
        <div
          className={clsx(
            'p-4 rounded-lg flex items-center gap-3',
            message.type === 'success'
              ? 'bg-green-50 text-green-700 border border-green-200'
              : 'bg-red-50 text-red-700 border border-red-200'
          )}
        >
          {message.type === 'success' ? <CheckCircle className="w-5 h-5" /> : <AlertCircle className="w-5 h-5" />}
          <span>{message.text}</span>
        </div>
      )}

      {/* Overview */}
      <Card>
        <CardContent className="p-6">
          <h2 className="text-lg font-semibold text-secondary-900 mb-4">{t('householdOverview')}</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-secondary-500">{t('householdReference')}</p>
              <p className="font-medium text-secondary-900">{household.household_reference}</p>
            </div>
            <div>
              <p className="text-secondary-500">{t('primaryContact')}</p>
              <p className="font-medium text-secondary-900">{user?.full_name}</p>
            </div>
            <div>
              <p className="text-secondary-500">{t('recordStatus')}</p>
              <Badge variant={household.record_status === 'active' ? 'success' : 'secondary'}>
                {household.record_status === 'active' ? t('active') : t('inactive')}
              </Badge>
            </div>
            <div>
              <p className="text-secondary-500">{t('informationStatus')}</p>
              <Badge variant="info">
                {t(
                  informationStatusOptions.find((o) => o.value === household.information_status)?.labelKey ||
                    'notProvided'
                )}
              </Badge>
            </div>
            <div>
              <p className="text-secondary-500">{t('householdComposition')}</p>
              <p className="font-medium text-secondary-900">
                {household.household_size ?? activeMembers.length} {t('members')}
              </p>
            </div>
            <div>
              <p className="text-secondary-500">{t('location')}</p>
              <p className="font-medium text-secondary-900 flex items-center gap-1">
                <MapPin className="w-4 h-4" />
                {[household.district, household.city].filter(Boolean).join(', ') || t('notProvided')}
              </p>
            </div>
          </div>
          <div className="mt-4">
            <Link to="/family">
              <Button variant="outline" size="sm">
                <Users className="w-4 h-4 mr-2" />
                {t('viewFamily')} ({activeMembers.length})
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>

      {/* Editable profile */}
      <Card>
        <CardContent className="p-6">
          <h2 className="text-lg font-semibold text-secondary-900 mb-4">{t('editHousehold')}</h2>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <Input label={t('contactPhone')} {...form.register('contact_phone')} />
              <Input
                label={t('contactEmail')}
                type="email"
                {...form.register('contact_email')}
                error={form.formState.errors.contact_email?.message}
              />
              <Input label={t('address')} {...form.register('address')} />
              <Input label={t('city')} {...form.register('city')} />
              <Input label={t('district')} {...form.register('district')} />
              <Input
                label={t('householdSize')}
                type="number"
                min="1"
                max="50"
                {...form.register('household_size', {
                  setValueAs: (v) => (v === '' || v === null || v === undefined ? undefined : Number(v)),
                })}
                error={form.formState.errors.household_size?.message}
              />
            </div>

            <div className="border-t border-secondary-200 pt-6">
              <h3 className="font-medium text-secondary-900 mb-4">{t('housingSituation')}</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Select label={t('housingType')} options={housingTypeOptions} {...form.register('housing_type')} />
                <Select label={t('housingStatus')} options={housingStatusOptions} {...form.register('housing_status')} />
              </div>
              <div className="mt-6">
                <Textarea label={t('livingConditions')} {...form.register('living_conditions')} />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <Select
                label={t('informationStatus')}
                options={informationStatusOptions.map((o) => ({ value: o.value, label: t(o.labelKey) }))}
                {...form.register('information_status')}
              />
            </div>

            <Button type="submit" loading={updateHousehold.isPending}>
              <Save className="w-4 h-4 mr-2" />
              {t('save')}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}