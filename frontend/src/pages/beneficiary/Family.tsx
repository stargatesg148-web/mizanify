import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Plus, Edit2, User, UserCheck, Calendar, HeartPulse, UserX, AlertCircle } from 'lucide-react';
import { api } from '../../services/api';
import type { FamilyMember } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Select, Textarea } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';

const familyMemberSchema = z.object({
  full_name: z.string().min(2, 'Name must be at least 2 characters'),
  full_name_en: z.string().optional(),
  family_relationship: z.string().min(1, 'Relationship is required'),
  date_of_birth: z.string().optional(),
  gender: z.string().optional(),
  national_id: z.string().optional(),
  has_disability: z.boolean(),
  disability_details: z.string().optional(),
  medical_conditions: z.string().optional(),
  is_dependent: z.boolean(),
  support_needs: z.string().optional(),
  notes: z.string().optional(),
});

type FamilyMemberForm = z.infer<typeof familyMemberSchema>;

const emptyForm: FamilyMemberForm = {
  full_name: '',
  full_name_en: '',
  family_relationship: '',
  date_of_birth: '',
  gender: '',
  national_id: '',
  has_disability: false,
  disability_details: '',
  medical_conditions: '',
  is_dependent: true,
  support_needs: '',
  notes: '',
};

export default function BeneficiaryFamily() {
  const { t } = useLanguage();
  const queryClient = useQueryClient();
  const [showModal, setShowModal] = useState(false);
  const [editingMember, setEditingMember] = useState<FamilyMember | null>(null);
  const [deactivatingMember, setDeactivatingMember] = useState<FamilyMember | null>(null);
  const [showInactive, setShowInactive] = useState(false);

  const { data: household, isLoading, error } = useQuery({
    queryKey: ['household'],
    queryFn: () => api.getMyHousehold(),
  });

  const form = useForm<FamilyMemberForm>({
    resolver: zodResolver(familyMemberSchema),
    defaultValues: emptyForm,
  });

  const createMember = useMutation({
    mutationFn: (data: FamilyMemberForm) => api.createHouseholdMember(household!.id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['household'] });
      setShowModal(false);
      form.reset(emptyForm);
    },
  });

  const updateMember = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<FamilyMemberForm> }) =>
      api.updateHouseholdMember(household!.id, id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['household'] });
      setShowModal(false);
      setEditingMember(null);
      form.reset(emptyForm);
    },
  });

  const deactivateMember = useMutation({
    mutationFn: (id: number) => api.deactivateHouseholdMember(household!.id, id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['household'] });
      setDeactivatingMember(null);
    },
  });

  const openCreateModal = () => {
    setEditingMember(null);
    form.reset(emptyForm);
    setShowModal(true);
  };

  const openEditModal = (member: FamilyMember) => {
    setEditingMember(member);
    form.reset({
      full_name: member.full_name,
      full_name_en: member.full_name_en || '',
      family_relationship: member.family_relationship || '',
      date_of_birth: member.date_of_birth ? member.date_of_birth.split('T')[0] : '',
      gender: member.gender || '',
      national_id: member.national_id || '',
      has_disability: member.has_disability,
      disability_details: member.disability_details || '',
      medical_conditions: member.medical_conditions || '',
      is_dependent: member.is_dependent,
      support_needs: member.support_needs || '',
      notes: member.notes || '',
    });
    setShowModal(true);
  };

  const handleSubmit = (data: FamilyMemberForm) => {
    if (editingMember) {
      updateMember.mutate({ id: editingMember.id, data });
    } else {
      createMember.mutate(data);
    }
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

  const members = household?.members || [];
  const visibleMembers = showInactive ? members : members.filter((m) => m.member_status === 'active');

  const relationshipOptions = [
    { value: 'spouse', label: t('spouse') },
    { value: 'child', label: t('child') },
    { value: 'parent', label: t('parent') },
    { value: 'sibling', label: t('sibling') },
    { value: 'grandparent', label: t('grandparent') },
    { value: 'grandchild', label: t('grandchild') },
    { value: 'other', label: t('other') },
  ];

  const genderOptions = [
    { value: '', label: t('selectGender') || t('gender') },
    { value: 'male', label: t('male') },
    { value: 'female', label: t('female') },
    { value: 'other', label: t('other') },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('familyMembers')}</h1>
          <p className="text-secondary-500">{t('familyDescription') || t('familyMembers')}</p>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-secondary-600">
            <input
              type="checkbox"
              className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
            />
            {t('showInactive')}
          </label>
          <Button onClick={openCreateModal}>
            <Plus className="w-4 h-4 mr-2" />
            {t('addMember')}
          </Button>
        </div>
      </div>

      {visibleMembers.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {visibleMembers.map((member) => (
            <Card key={member.id} className="hover:shadow-md transition-shadow">
              <CardContent className="p-6">
                <div className="flex items-start gap-4">
                  <div className="w-14 h-14 rounded-full bg-secondary-100 flex items-center justify-center flex-shrink-0">
                    <User className="w-7 h-7 text-secondary-600" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="font-medium text-secondary-900 truncate">{member.full_name}</h3>
                    <p className="text-sm text-secondary-500 capitalize">{member.family_relationship ? t(member.family_relationship) : t('notProvided')}</p>
                    {member.member_status !== 'active' && (
                      <Badge variant="secondary" size="sm" className="mt-1">
                        {t('inactive')}
                      </Badge>
                    )}
                    <div className="flex items-center gap-3 mt-2 text-xs text-secondary-500 flex-wrap">
                      {member.date_of_birth && (
                        <span className="flex items-center gap-1">
                          <Calendar className="w-3 h-3" />
                          {new Date(member.date_of_birth).toLocaleDateString()}
                        </span>
                      )}
                      {member.is_dependent && (
                        <span className="flex items-center gap-1 text-primary-600">
                          <UserCheck className="w-3 h-3" />
                          {t('dependent')}
                        </span>
                      )}
                      {member.has_disability && (
                        <span className="flex items-center gap-1 text-red-600">
                          <HeartPulse className="w-3 h-3" />
                          {t('hasDisability')}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <Button variant="ghost" size="sm" onClick={() => openEditModal(member)} aria-label={t('edit')}>
                      <Edit2 className="w-4 h-4" />
                    </Button>
                    {member.member_status === 'active' && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setDeactivatingMember(member)}
                        className="text-red-600 hover:bg-red-50"
                        aria-label={t('deactivate')}
                      >
                        <UserX className="w-4 h-4" />
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="text-center py-12">
          <User className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noFamilyMembers') || t('familyMembers')}</h3>
          <p className="text-secondary-500 mb-4">{t('noFamilyMembersDescription') || t('familyDescription')}</p>
          <Button onClick={openCreateModal}>
            <Plus className="w-4 h-4 mr-2" />
            {t('addFirstMember') || t('addMember')}
          </Button>
        </Card>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200">
              <CardTitle>{editingMember ? t('editMember') || t('edit') : t('addMember')}</CardTitle>
            </CardHeader>
            <form onSubmit={form.handleSubmit(handleSubmit)} className="p-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Input label={t('fullName')} {...form.register('full_name')} error={form.formState.errors.full_name?.message} />
                <Input label={t('fullNameEn')} {...form.register('full_name_en')} />
                <Select label={t('relationship')} options={relationshipOptions} {...form.register('family_relationship')} error={form.formState.errors.family_relationship?.message} />
                <Input label={t('dateOfBirth')} type="date" {...form.register('date_of_birth')} />
                <Select label={t('gender')} options={genderOptions} {...form.register('gender')} />
                <Input label={t('nationalId')} {...form.register('national_id')} />
              </div>
              <div className="flex items-center gap-3">
                <input type="checkbox" id="has_disability" className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" {...form.register('has_disability')} />
                <label htmlFor="has_disability" className="text-sm font-medium text-secondary-700">{t('hasDisability')}</label>
              </div>
              {form.watch('has_disability') && (
                <Textarea label={t('disabilityDetails')} {...form.register('disability_details')} />
              )}
              <Textarea label={t('medicalConditions')} {...form.register('medical_conditions')} />
              <Textarea label={t('supportNeeds')} {...form.register('support_needs')} />
              <Textarea label={t('notes')} {...form.register('notes')} />
              <div className="flex items-center gap-3">
                <input type="checkbox" id="is_dependent" className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" {...form.register('is_dependent')} />
                <label htmlFor="is_dependent" className="text-sm font-medium text-secondary-700">{t('dependent')}</label>
              </div>
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => setShowModal(false)}>
                  {t('cancel')}
                </Button>
                <Button type="submit" className="flex-1" loading={createMember.isPending || updateMember.isPending}>
                  {editingMember ? t('update') || t('save') : t('create')}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {deactivatingMember && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setDeactivatingMember(null)}>
          <div className="bg-white rounded-xl w-full max-w-md p-6" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('confirmDeactivate')}</h3>
            <p className="text-secondary-600 mb-4">{t('confirmDeactivateMember', { name: deactivatingMember.full_name })}</p>
            <div className="flex gap-3 justify-end">
              <Button variant="secondary" onClick={() => setDeactivatingMember(null)}>{t('cancel')}</Button>
              <Button variant="danger" onClick={() => deactivateMember.mutate(deactivatingMember.id)} loading={deactivateMember.isPending}>
                {t('deactivate')}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}