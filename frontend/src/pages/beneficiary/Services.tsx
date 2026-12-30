import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FolderOpen, Clock, DollarSign, FileText, Shield, Search, MapPin } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input, Select } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';

const availabilityVariant: Record<string, 'success' | 'warning' | 'danger' | 'secondary'> = {
  available: 'success',
  limited: 'warning',
  temporarily_unavailable: 'danger',
  unknown: 'secondary',
};

const availabilityLabelKey: Record<string, string> = {
  available: 'available',
  limited: 'limitedAvailability',
  temporarily_unavailable: 'temporarilyUnavailable',
  unknown: 'unknownAvailability',
};

export default function BeneficiaryServices() {
  const { t } = useLanguage();
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');

  const { data: categories } = useQuery({
    queryKey: ['service-categories'],
    queryFn: () => api.listServiceCategories(),
  });

  const { data, isLoading, error } = useQuery({
    queryKey: ['services', search, category],
    queryFn: () =>
      api.listServices({
        page: 1,
        page_size: 50,
        search: search || undefined,
        category: category || undefined,
      }),
  });

  const services = data?.items || [];

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  if (error) {
    return (
      <div className="p-4 rounded-lg bg-red-50 text-red-700 border border-red-200">
        {t('error')}
      </div>
    );
  }

  const categoryOptions = [
    { value: '', label: t('allCategories') },
    ...(categories || []).map((c) => ({ value: c.name, label: c.name_en || c.name })),
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-secondary-900">{t('serviceDirectory')}</h1>
        <p className="text-secondary-500 mt-1">{t('servicesDescription')}</p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="flex-1">
          <Input
            label={t('searchServices')}
            leftIcon={<Search className="w-4 h-4 text-secondary-400" />}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="sm:w-64">
          <Select label={t('category')} options={categoryOptions} value={category} onChange={(e) => setCategory(e.target.value)} />
        </div>
      </div>

      {services.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {services.map((service) => (
            <Card key={service.id} className="hover:shadow-md transition-shadow h-full">
              <CardContent className="p-6">
                <div className="flex items-start justify-between gap-4 mb-4">
                  <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center flex-shrink-0">
                    <FolderOpen className="w-6 h-6 text-primary-600" />
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge variant="secondary">{service.category}</Badge>
                    <Badge variant={availabilityVariant[service.availability] || 'secondary'} size="sm">
                      {t(availabilityLabelKey[service.availability] || 'unknownAvailability')}
                    </Badge>
                  </div>
                </div>

                <h3 className="text-lg font-semibold text-secondary-900 mb-2">{service.name}</h3>
                {service.name_en && <p className="text-sm text-secondary-500 mb-3">{service.name_en}</p>}

                {service.description && (
                  <p className="text-secondary-600 text-sm mb-4 line-clamp-3">{service.description}</p>
                )}

                <div className="space-y-2 mb-4 text-sm">
                  {service.coverage_area && (
                    <div className="flex items-center gap-2 text-secondary-600">
                      <MapPin className="w-4 h-4 text-secondary-400" />
                      <span>{service.coverage_area}</span>
                    </div>
                  )}
                  {service.max_amount !== undefined && service.max_amount !== null && (
                    <div className="flex items-center gap-2 text-secondary-600">
                      <DollarSign className="w-4 h-4 text-secondary-400" />
                      <span>{t('maxAmount')}: {service.max_amount.toLocaleString()} {t('currency')}</span>
                    </div>
                  )}
                  {service.duration_days && (
                    <div className="flex items-center gap-2 text-secondary-600">
                      <Clock className="w-4 h-4 text-secondary-400" />
                      <span>{t('duration')}: {service.duration_days} {t('days')}</span>
                    </div>
                  )}
                  <div className="flex items-center gap-2 text-secondary-600">
                    <Shield className="w-4 h-4 text-secondary-400" />
                    <span>{service.requires_approval ? t('requiresApproval') : t('autoApproval')}</span>
                  </div>
                </div>

                <Link to={`/services/${service.id}`}>
                  <Button className="w-full" variant="outline">
                    <FileText className="w-4 h-4 mr-2" />
                    {t('viewService')}
                  </Button>
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="text-center py-12">
          <FolderOpen className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900 mb-2">
            {search || category ? t('noServicesFound') : t('noServicesAvailable')}
          </h3>
          <p className="text-secondary-500">{t('noServicesDescription')}</p>
        </Card>
      )}
    </div>
  );
}