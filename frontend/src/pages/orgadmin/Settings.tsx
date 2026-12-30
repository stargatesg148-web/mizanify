import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Building2, Save, Globe, Shield, Bell, Palette, Database, Users, Key, CheckCircle, AlertCircle, Clock } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Textarea, Select } from '../../components/ui/Input';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { useAuth } from '../../contexts/AuthContext';
import { clsx } from 'clsx';

const orgSettingsSchema = z.object({
  name: z.string().min(2, 'Name must be at least 2 characters'),
  name_en: z.string().optional(),
  code: z.string().min(2, 'Code must be at least 2 characters'),
  description: z.string().optional(),
  is_active: z.boolean(),
});

type OrgSettingsForm = z.infer<typeof orgSettingsSchema>;

export default function OrgAdminSettings() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const orgId = user?.organization_id ?? 1;
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<'general' | 'branding' | 'notifications' | 'security'>('general');
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const { data: organization, isLoading } = useQuery({
    queryKey: ['organization-settings'],
    queryFn: () => api.getOrganization(orgId),
  });

  const form = useForm<OrgSettingsForm>({
    resolver: zodResolver(orgSettingsSchema),
    defaultValues: {
      name: '',
      name_en: '',
      code: '',
      description: '',
      is_active: true,
    },
  });

  const updateOrg = useMutation({
    mutationFn: (data: OrgSettingsForm) => api.updateOrganization(orgId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['organization-settings'] });
      setMessage({ type: 'success', text: t('settingsSaved') });
    },
    onError: (error: any) => {
      setMessage({ type: 'error', text: error.response?.data?.detail || t('error') });
    },
  });

  const handleSubmit = (data: OrgSettingsForm) => {
    updateOrg.mutate(data);
  };

  // Initialize form with organization data (must run unconditionally, before early returns)
  useEffect(() => {
    if (organization) {
      form.reset({
        name: organization.name,
        name_en: organization.name_en || '',
        code: organization.code,
        description: organization.description || '',
        is_active: organization.is_active,
      });
    }
  }, [organization, form]);

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  if (!organization) {
    return (
      <div className="text-center py-12">
        <Building2 className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
        <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('organizationNotFound')}</h3>
      </div>
    );
  }

  const tabs = [
    { id: 'general', label: t('general'), icon: Building2 },
    { id: 'branding', label: t('branding'), icon: Palette },
    { id: 'notifications', label: t('notifications'), icon: Bell },
    { id: 'security', label: t('security'), icon: Shield },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center">
          <Building2 className="w-6 h-6 text-primary-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('organizationSettings')}</h1>
          <p className="text-secondary-500">{t('organizationSettingsDescription')}</p>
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
        <nav className="flex gap-4" aria-label="Settings tabs">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                className={clsx('pb-3 px-1 border-b-2 font-medium text-sm flex items-center gap-2 transition-colors', activeTab === tab.id ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700')}
                onClick={() => setActiveTab(tab.id as typeof activeTab)}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Tab Content */}
      <Card>
        <CardContent className="p-6">
          <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-6">
            {activeTab === 'general' && (
              <div className="space-y-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <Input label={t('organizationName')} {...form.register('name')} error={form.formState.errors.name?.message} />
                  <Input label={t('organizationNameEn')} {...form.register('name_en')} />
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <Input label={t('organizationCode')} {...form.register('code')} disabled />
                  <Select
                    label={t('status')}
                    options={[
                      { value: 'true', label: t('active') },
                      { value: 'false', label: t('inactive') },
                    ]}
                    {...form.register('is_active', { setValueAs: (v) => v === 'true' })}
                  />
                </div>
                <Textarea label={t('description')} {...form.register('description')} rows={4} />
              </div>
            )}

            {activeTab === 'branding' && (
              <div className="space-y-6">
                <div>
                  <h3 className="font-medium text-secondary-900 mb-4">{t('brandingSettings')}</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div className="p-4 border-2 border-dashed border-secondary-300 rounded-lg text-center">
                      <Globe className="w-8 h-8 mx-auto text-secondary-400 mb-2" />
                      <p className="text-secondary-600">{t('logoUpload')}</p>
                      <p className="text-sm text-secondary-400 mt-1">{t('logoUploadDescription')}</p>
                    </div>
                    <div className="p-4 border-2 border-dashed border-secondary-300 rounded-lg text-center">
                      <Palette className="w-8 h-8 mx-auto text-secondary-400 mb-2" />
                      <p className="text-secondary-600">{t('colorScheme')}</p>
                      <p className="text-sm text-secondary-400 mt-1">{t('colorSchemeDescription')}</p>
                    </div>
                  </div>
                  <div className="p-4 bg-secondary-50 rounded-lg">
                    <p className="text-sm text-secondary-600">{t('brandingComingSoon')}</p>
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'notifications' && (
              <div className="space-y-6">
                <h3 className="font-medium text-secondary-900 mb-4">{t('notificationSettings')}</h3>
                <div className="space-y-4">
                  {[
                    { id: 'email_new_request', label: t('emailNewRequest'), description: t('emailNewRequestDesc') },
                    { id: 'email_status_change', label: t('emailStatusChange'), description: t('emailStatusChangeDesc') },
                    { id: 'email_assignment', label: t('emailAssignment'), description: t('emailAssignmentDesc') },
                    { id: 'push_notifications', label: t('pushNotifications'), description: t('pushNotificationsDesc') },
                    { id: 'sms_notifications', label: t('smsNotifications'), description: t('smsNotificationsDesc') },
                  ].map((item) => (
                    <div key={item.id} className="flex items-center justify-between p-4 bg-secondary-50 rounded-lg">
                      <div>
                        <p className="font-medium text-secondary-900">{item.label}</p>
                        <p className="text-sm text-secondary-500">{item.description}</p>
                      </div>
                      <div className="relative">
                        <input type="checkbox" id={item.id} defaultChecked className="sr-only peer" />
                        <label htmlFor={item.id} className="w-11 h-6 bg-secondary-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary-600" />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTab === 'security' && (
              <div className="space-y-6">
                <h3 className="font-medium text-secondary-900 mb-4">{t('securitySettings')}</h3>
                <div className="space-y-4">
                  {[
                    { id: 'two_factor', label: t('twoFactorAuth'), description: t('twoFactorAuthDesc'), icon: Key },
                    { id: 'session_timeout', label: t('sessionTimeout'), description: t('sessionTimeoutDesc'), icon: Clock },
                    { id: 'password_policy', label: t('passwordPolicy'), description: t('passwordPolicyDesc'), icon: Shield },
                    { id: 'audit_logging', label: t('auditLogging'), description: t('auditLoggingDesc'), icon: Database },
                    { id: 'ip_whitelist', label: t('ipWhitelist'), description: t('ipWhitelistDesc'), icon: Users },
                  ].map((item) => (
                    <div key={item.id} className="flex items-center justify-between p-4 bg-secondary-50 rounded-lg">
                      <div className="flex items-center gap-4">
                        <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center">
                          <item.icon className="w-5 h-5 text-primary-600" />
                        </div>
                        <div>
                          <p className="font-medium text-secondary-900">{item.label}</p>
                          <p className="text-sm text-secondary-500">{item.description}</p>
                        </div>
                      </div>
                      <Button variant="outline" size="sm">{t('configure')}</Button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="flex gap-3 pt-6 border-t border-secondary-200">
              <Button type="submit" loading={updateOrg.isPending}>
                <Save className="w-4 h-4 mr-2" />
                {t('saveSettings')}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}