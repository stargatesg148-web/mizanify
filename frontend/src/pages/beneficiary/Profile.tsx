import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { User, Save, AlertCircle, CheckCircle } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea, Select } from '../../components/ui/Input';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const profileSchema = z.object({
  full_name: z.string().min(2, 'Name must be at least 2 characters'),
  full_name_en: z.string().optional(),
  phone: z.string().optional(),
  national_id: z.string().optional(),
  date_of_birth: z.string().optional(),
  gender: z.string().optional(),
});

const profileUpdateSchema = z.object({
  address: z.string().optional(),
  city: z.string().optional(),
  district: z.string().optional(),
  postal_code: z.string().optional(),
  household_size: z.number().min(1).max(50),
  monthly_income: z.number().optional(),
  income_source: z.string().optional(),
  housing_type: z.string().optional(),
  has_disability: z.boolean(),
  disability_details: z.string().optional(),
  medical_conditions: z.string().optional(),
  special_circumstances: z.string().optional(),
  consent_given: z.boolean(),
});

type ProfileForm = z.infer<typeof profileSchema>;
type ProfileUpdateForm = z.infer<typeof profileUpdateSchema>;

export default function BeneficiaryProfile() {
  const { t } = useLanguage();
  const { user, refreshUser } = useAuth();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<'personal' | 'profile' | 'consent'>('personal');
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const { data: beneficiaryProfile, isLoading } = useQuery({
    queryKey: ['beneficiary-profile'],
    queryFn: () => api.getBeneficiaryProfile(),
  });

  const personalForm = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      full_name: user?.full_name || '',
      full_name_en: user?.full_name_en || '',
      phone: user?.phone || '',
      national_id: user?.national_id || '',
      date_of_birth: user?.date_of_birth ? user.date_of_birth.split('T')[0] : '',
      gender: user?.gender || '',
    },
  });

  const profileForm = useForm<ProfileUpdateForm>({
    resolver: zodResolver(profileUpdateSchema),
    defaultValues: {
      address: '',
      city: '',
      district: '',
      postal_code: '',
      household_size: 1,
      monthly_income: undefined,
      income_source: '',
      housing_type: '',
      has_disability: false,
      disability_details: '',
      medical_conditions: '',
      special_circumstances: '',
      consent_given: false,
    },
  });

  // Populate profile form when data loads
  useEffect(() => {
    if (beneficiaryProfile) {
      profileForm.reset({
        address: beneficiaryProfile.address || '',
        city: beneficiaryProfile.city || '',
        district: beneficiaryProfile.district || '',
        postal_code: beneficiaryProfile.postal_code || '',
        household_size: beneficiaryProfile.household_size || 1,
        monthly_income: beneficiaryProfile.monthly_income ?? undefined,
        income_source: beneficiaryProfile.income_source || '',
        housing_type: beneficiaryProfile.housing_type || '',
        has_disability: beneficiaryProfile.has_disability || false,
        disability_details: beneficiaryProfile.disability_details || '',
        medical_conditions: beneficiaryProfile.medical_conditions || '',
        special_circumstances: beneficiaryProfile.special_circumstances || '',
        consent_given: beneficiaryProfile.consent_given || false,
      });
    }
  }, [beneficiaryProfile, profileForm]);

  const updatePersonal = useMutation({
    mutationFn: (data: ProfileForm) => api.updateCurrentUser(data),
    onSuccess: () => {
      refreshUser();
      setMessage({ type: 'success', text: t('profileUpdated') });
    },
    onError: (error: any) => {
      setMessage({ type: 'error', text: error.response?.data?.detail || t('error') });
    },
  });

  const updateProfile = useMutation({
    mutationFn: (data: ProfileUpdateForm) => api.updateBeneficiaryProfile(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['beneficiary-profile'] });
      setMessage({ type: 'success', text: t('profileUpdated') });
    },
    onError: (error: any) => {
      setMessage({ type: 'error', text: error.response?.data?.detail || t('error') });
    },
  });

  const handlePersonalSubmit = (data: ProfileForm) => {
    updatePersonal.mutate(data);
  };

  const handleProfileSubmit = (data: ProfileUpdateForm) => {
    updateProfile.mutate(data);
  };

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <div className="w-16 h-16 rounded-full bg-primary-100 flex items-center justify-center">
          <User className="w-8 h-8 text-primary-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('profile')}</h1>
          <p className="text-secondary-500">{t('profileDescription')}</p>
        </div>
      </div>

      {message && (
        <div className={clsx(
          'p-4 rounded-lg flex items-center gap-3',
          message.type === 'success' ? 'bg-green-50 text-green-700 border border-green-200' : 'bg-red-50 text-red-700 border border-red-200'
        )}>
          {message.type === 'success' ? <CheckCircle className="w-5 h-5" /> : <AlertCircle className="w-5 h-5" />}
          <span>{message.text}</span>
        </div>
      )}

      {/* Tabs */}
      <div className="border-b border-secondary-200">
        <nav className="flex gap-4" aria-label="Profile tabs">
          <button
            className={clsx('pb-3 px-1 border-b-2 font-medium text-sm transition-colors', activeTab === 'personal' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')}
            onClick={() => setActiveTab('personal')}
          >
            {t('personalInfo')}
          </button>
          <button
            className={clsx('pb-3 px-1 border-b-2 font-medium text-sm transition-colors', activeTab === 'profile' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')}
            onClick={() => setActiveTab('profile')}
          >
            {t('beneficiaryProfile')}
          </button>
          <button
            className={clsx('pb-3 px-1 border-b-2 font-medium text-sm transition-colors', activeTab === 'consent' ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')}
            onClick={() => setActiveTab('consent')}
          >
            {t('consent')}
          </button>
        </nav>
      </div>

      {/* Tab Content */}
      <Card>
        <CardContent className="p-6">
          {activeTab === 'personal' && (
            <form onSubmit={personalForm.handleSubmit(handlePersonalSubmit)} className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Input
                  label={t('fullName')}
                  {...personalForm.register('full_name')}
                  error={personalForm.formState.errors.full_name?.message}
                />
                <Input
                  label={t('fullNameEn')}
                  {...personalForm.register('full_name_en')}
                />
                <Input
                  label={t('email')}
                  type="email"
                  defaultValue={user?.email}
                  disabled
                />
                <Input
                  label={t('phone')}
                  {...personalForm.register('phone')}
                />
                <Input
                  label={t('nationalId')}
                  {...personalForm.register('national_id')}
                />
                <Input
                  label={t('dateOfBirth')}
                  type="date"
                  {...personalForm.register('date_of_birth')}
                />
                <Select
                  label={t('gender')}
                  options={[
                    { value: '', label: t('selectGender') },
                    { value: 'male', label: t('male') },
                    { value: 'female', label: t('female') },
                    { value: 'other', label: t('other') },
                  ]}
                  {...personalForm.register('gender')}
                />
              </div>
              <Button type="submit" loading={updatePersonal.isPending}>
                <Save className="w-4 h-4 mr-2" />
                {t('save')}
              </Button>
            </form>
          )}

          {activeTab === 'profile' && (
            <form onSubmit={profileForm.handleSubmit(handleProfileSubmit)} className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Input
                  label={t('address')}
                  {...profileForm.register('address')}
                />
                <Input
                  label={t('city')}
                  {...profileForm.register('city')}
                />
                <Input
                  label={t('district')}
                  {...profileForm.register('district')}
                />
                <Input
                  label={t('postalCode')}
                  {...profileForm.register('postal_code')}
                />
                <Input
                  label={t('householdSize')}
                  type="number"
                  min="1"
                  max="50"
                  {...profileForm.register('household_size', { valueAsNumber: true })}
                />
                <Input
                  label={t('monthlyIncome')}
                  type="number"
                  min="0"
                  {...profileForm.register('monthly_income', { valueAsNumber: true })}
                />
                <Input
                  label={t('incomeSource')}
                  {...profileForm.register('income_source')}
                />
                <Select
                  label={t('housingType')}
                  options={[
                    { value: '', label: t('selectHousing') },
                    { value: 'owned', label: t('owned') },
                    { value: 'rented', label: t('rented') },
                    { value: 'shared', label: t('shared') },
                    { value: 'temporary', label: t('temporary') },
                    { value: 'other', label: t('other') },
                  ]}
                  {...profileForm.register('housing_type')}
                />
              </div>

              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    id="has_disability"
                    className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500"
                    {...profileForm.register('has_disability')}
                  />
                  <label htmlFor="has_disability" className="text-sm font-medium text-secondary-700">
                    {t('hasDisability')}
                  </label>
                </div>
                
                {profileForm.watch('has_disability') && (
                  <Textarea
                    label={t('disabilityDetails')}
                    {...profileForm.register('disability_details')}
                  />
                )}

                <Textarea
                  label={t('medicalConditions')}
                  {...profileForm.register('medical_conditions')}
                />

                <Textarea
                  label={t('specialCircumstances')}
                  {...profileForm.register('special_circumstances')}
                />
              </div>

              <Button type="submit" loading={updateProfile.isPending}>
                <Save className="w-4 h-4 mr-2" />
                {t('save')}
              </Button>
            </form>
          )}

          {activeTab === 'consent' && (
            <div className="space-y-6">
              <div className="p-4 bg-secondary-50 rounded-lg">
                <h3 className="font-medium text-secondary-900 mb-2">{t('consentInformation')}</h3>
                <p className="text-secondary-600 text-sm mb-4">{t('consentDescription')}</p>
                <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    id="consent_given"
                    className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500"
                    {...profileForm.register('consent_given')}
                  />
                  <label htmlFor="consent_given" className="text-sm text-secondary-700">
                    {t('consentAgree')}
                  </label>
                </div>
              </div>
              <Button onClick={() => profileForm.handleSubmit(handleProfileSubmit)()} loading={updateProfile.isPending}>
                <Save className="w-4 h-4 mr-2" />
                {t('saveConsent')}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}