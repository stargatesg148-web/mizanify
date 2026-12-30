import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Plus, Edit2, Trash2, User, Search, Filter, ChevronDown, Mail, Phone, Shield, Building2, Save, X } from 'lucide-react';
import { api } from '../../services/api';
import type { User } from '../../types';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

const userSchema = z.object({
  email: z.string().email('Invalid email'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  full_name: z.string().min(2, 'Name must be at least 2 characters'),
  full_name_en: z.string().optional(),
  phone: z.string().optional(),
  national_id: z.string().optional(),
  date_of_birth: z.string().optional(),
  gender: z.string().optional(),
  role: z.enum(['beneficiary', 'case_worker', 'supervisor', 'org_admin']),
  organization_id: z.number().optional(),
});

const userUpdateSchema = z.object({
  full_name: z.string().min(2).optional(),
  full_name_en: z.string().optional(),
  phone: z.string().optional(),
  date_of_birth: z.string().optional(),
  gender: z.string().optional(),
  is_active: z.boolean().optional(),
  role: z.enum(['beneficiary', 'case_worker', 'supervisor', 'org_admin']).optional(),
});

type UserForm = z.infer<typeof userSchema>;
type UserUpdateForm = z.infer<typeof userUpdateSchema>;

export default function OrgAdminUsers() {
  const { t } = useLanguage();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);

  const { data: users, isLoading, refetch } = useQuery({
    queryKey: ['org-users', page, searchQuery, roleFilter, statusFilter],
    queryFn: () => api.listUsers({ page, page_size: 15, role: roleFilter || undefined, is_active: statusFilter === 'active' ? true : statusFilter === 'inactive' ? false : undefined }),
    placeholderData: (previousData) => previousData,
  });

  const form = useForm<UserForm>({
    resolver: zodResolver(userSchema),
    defaultValues: {
      email: '',
      password: '',
      full_name: '',
      full_name_en: '',
      phone: '',
      national_id: '',
      date_of_birth: '',
      gender: '',
      role: 'beneficiary',
      organization_id: undefined,
    },
  });

  const updateForm = useForm<UserUpdateForm>({
    resolver: zodResolver(userUpdateSchema),
    defaultValues: {
      full_name: '',
      full_name_en: '',
      phone: '',
      date_of_birth: '',
      gender: '',
      is_active: true,
      role: 'beneficiary',
    },
  });

  const createUser = useMutation({
    mutationFn: (data: UserForm) => api.createUser(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['org-users'] });
      setShowModal(false);
      form.reset();
    },
  });

  const updateUser = useMutation({
    mutationFn: ({ id, data }: { id: number; data: UserUpdateForm }) => api.updateUser(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['org-users'] });
      setShowModal(false);
      setEditingUser(null);
      updateForm.reset();
    },
  });

  const deactivateUser = useMutation({
    mutationFn: (id: number) => api.deactivateUser(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['org-users'] }),
  });

  const openCreateModal = () => {
    setEditingUser(null);
    form.reset({
      email: '',
      password: '',
      full_name: '',
      full_name_en: '',
      phone: '',
      national_id: '',
      date_of_birth: '',
      gender: '',
      role: 'beneficiary',
      organization_id: undefined,
    });
    setShowModal(true);
  };

  const openEditModal = (user: User) => {
    setEditingUser(user);
    updateForm.reset({
      full_name: user.full_name,
      full_name_en: user.full_name_en || '',
      phone: user.phone || '',
      date_of_birth: user.date_of_birth ? user.date_of_birth.split('T')[0] : '',
      gender: user.gender || '',
      is_active: user.is_active,
      role: user.role,
    });
    setShowModal(true);
  };

  const handleSubmit = (data: UserForm | UserUpdateForm) => {
    if (editingUser) {
      updateUser.mutate({ id: editingUser.id, data: data as UserUpdateForm });
    } else {
      createUser.mutate(data as UserForm);
    }
  };

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  const allUsers = users?.items || [];
  const totalPages = users?.total_pages || 1;

  const roleOptions = [
    { value: '', label: t('allRoles') },
    { value: 'beneficiary', label: t('beneficiary') },
    { value: 'case_worker', label: t('caseWorker') },
    { value: 'supervisor', label: t('supervisor') },
    { value: 'org_admin', label: t('orgAdmin') },
  ];

  const statusOptions = [
    { value: '', label: t('allStatuses') },
    { value: 'active', label: t('active') },
    { value: 'inactive', label: t('inactive') },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('userManagement')}</h1>
          <p className="text-secondary-500">{t('userManagementDescription')}</p>
        </div>
        <Button onClick={openCreateModal}>
          <Plus className="w-4 h-4 mr-2" />
          {t('addUser')}
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <form onSubmit={(e) => { e.preventDefault(); setPage(1); refetch(); }} className="flex flex-col sm:flex-row gap-4">
            <div className="flex-1">
              <Input
                placeholder={t('searchUsers')}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                leftIcon={<Search className="w-5 h-5 text-secondary-400" />}
              />
            </div>
            <Select
              label={t('filterByRole')}
              options={roleOptions}
              value={roleFilter}
              onChange={(e) => { setRoleFilter(e.target.value); setPage(1); refetch(); }}
              className="w-full sm:w-48"
            />
            <Select
              label={t('filterByStatus')}
              options={statusOptions}
              value={statusFilter}
              onChange={(e) => { setStatusFilter(e.target.value); setPage(1); refetch(); }}
              className="w-full sm:w-48"
            />
          </form>
        </CardContent>
      </Card>

      {/* Users Table */}
      <Card>
        {allUsers.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="table w-full">
                <thead>
                  <tr>
                    <th>{t('name')}</th>
                    <th>{t('email')}</th>
                    <th>{t('role')}</th>
                    <th>{t('status')}</th>
                    <th>{t('lastLogin')}</th>
                    <th className="text-center">{t('actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {allUsers.map((user) => (
                    <tr key={user.id}>
                      <td>
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
                            <User className="w-4 h-4 text-primary-600" />
                          </div>
                          <div>
                            <p className="font-medium">{user.full_name}</p>
                            {user.full_name_en && <p className="text-sm text-secondary-500">{user.full_name_en}</p>}
                          </div>
                        </div>
                      </td>
                      <td>{user.email}</td>
                      <td><Badge variant="secondary">{t(user.role)}</Badge></td>
                      <td>
                        <Badge variant={user.is_active ? 'success' : 'secondary'}>
                          {user.is_active ? t('active') : t('inactive')}
                        </Badge>
                      </td>
                      <td className="text-secondary-500">
                        {user.last_login ? new Date(user.last_login).toLocaleDateString() : t('never')}
                      </td>
                      <td className="text-center">
                        <div className="flex items-center justify-center gap-1">
                          <Button variant="ghost" size="sm" onClick={() => openEditModal(user)} aria-label={t('edit')}>
                            <Edit2 className="w-4 h-4" />
                          </Button>
                          {!user.is_active ? (
                            <Button variant="ghost" size="sm" onClick={() => deactivateUser.mutate(user.id)} className="text-red-600 hover:bg-red-50" aria-label={t('deactivate')}>
                              <Trash2 className="w-4 h-4" />
                            </Button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <CardContent className="p-4 border-t border-secondary-200">
                <div className="flex items-center justify-between">
                  <p className="text-sm text-secondary-500">
                    {t('showing', { 
                      start: (page - 1) * 15 + 1, 
                      end: Math.min(page * 15, users?.total || 0),
                      total: users?.total || 0
                    })}
                  </p>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}>
                      <ChevronDown className="w-4 h-4 rotate-180" />
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages}>
                      <ChevronDown className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            )}
          </>
        ) : (
          <CardContent className="text-center py-12">
            <User className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
            <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noUsersFound')}</h3>
            <p className="text-secondary-500 mb-4">{t('noUsersDescription')}</p>
            <Button onClick={openCreateModal}>
              <Plus className="w-4 h-4 mr-2" />
              {t('addFirstUser')}
            </Button>
          </CardContent>
        )}
      </Card>

      {/* Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={() => setShowModal(false)}>
          <div className="bg-white rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <CardHeader className="border-b border-secondary-200 flex justify-between items-center">
              <CardTitle>{editingUser ? t('editUser') : t('addUser')}</CardTitle>
              <Button variant="ghost" size="sm" onClick={() => setShowModal(false)}>
                <X className="w-5 h-5" />
              </Button>
            </CardHeader>
            <form onSubmit={editingUser ? updateForm.handleSubmit(handleSubmit) : form.handleSubmit(handleSubmit)} className="p-6 space-y-4">
              {!editingUser && (
                <>
                  <Input label={t('email')} type="email" {...form.register('email')} error={form.formState.errors.email?.message} />
                  <Input label={t('password')} type="password" {...form.register('password')} error={form.formState.errors.password?.message} />
                </>
              )}
              <Input label={t('fullName')} {...(editingUser ? updateForm.register('full_name') : form.register('full_name'))} error={editingUser ? updateForm.formState.errors.full_name?.message : form.formState.errors.full_name?.message} />
              <Input label={t('fullNameEn')} {...(editingUser ? updateForm.register('full_name_en') : form.register('full_name_en'))} />
              <Input label={t('phone')} {...(editingUser ? updateForm.register('phone') : form.register('phone'))} />
              {!editingUser && (
                <Input label={t('nationalId')} {...form.register('national_id')} />
              )}
              <Input label={t('dateOfBirth')} type="date" {...(editingUser ? updateForm.register('date_of_birth') : form.register('date_of_birth'))} />
              <Select
                label={t('gender')}
                options={[
                  { value: '', label: t('selectGender') },
                  { value: 'male', label: t('male') },
                  { value: 'female', label: t('female') },
                  { value: 'other', label: t('other') },
                ]}
                {...(editingUser ? updateForm.register('gender') : form.register('gender'))}
              />
              <Select
                label={t('role')}
                options={[
                  { value: 'beneficiary', label: t('beneficiary') },
                  { value: 'case_worker', label: t('caseWorker') },
                  { value: 'supervisor', label: t('supervisor') },
                  { value: 'org_admin', label: t('orgAdmin') },
                ]}
                {...(editingUser ? updateForm.register('role') : form.register('role'))}
              />
              {editingUser && (
                <div className="flex items-center gap-3">
                  <input type="checkbox" id="is_active" className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" {...updateForm.register('is_active')} />
                  <label htmlFor="is_active" className="text-sm font-medium text-secondary-700">{t('active')}</label>
                </div>
              )}
              <div className="flex gap-3 pt-4">
                <Button variant="secondary" type="button" className="flex-1" onClick={() => { setShowModal(false); setEditingUser(null); }}>
                  {t('cancel')}
                </Button>
                <Button type="submit" loading={createUser.isPending || updateUser.isPending}>
                  {editingUser ? t('update') : t('create')}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}