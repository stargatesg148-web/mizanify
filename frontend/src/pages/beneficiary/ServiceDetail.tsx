import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, FileText, MapPin, Clock, DollarSign, Shield, CheckCircle2, Circle } from 'lucide-react';
import { api } from '../../services/api';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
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

export default function BeneficiaryServiceDetail() {
  const { t } = useLanguage();
  const { id } = useParams<{ id: string }>();
  const serviceId = Number(id);

  const { data: service, isLoading, error } = useQuery({
    queryKey: ['service', serviceId],
    queryFn: () => api.getService(serviceId),
    enabled: !Number.isNaN(serviceId),
  });

  const { data: requirements } = useQuery({
    queryKey: ['service-requirements', serviceId],
    queryFn: () => api.listServiceRequirements(serviceId),
    enabled: !Number.isNaN(serviceId) && !!service,
  });

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  if (error || !service) {
    return (
      <div className="space-y-4">
        <Link to="/services" className="inline-flex items-center text-secondary-600 hover:text-secondary-900">
          <ArrowLeft className="w-4 h-4 mr-2" />
          {t('serviceDirectory')}
        </Link>
        <Card className="text-center py-12">
          <FileText className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900">{t('notFound')}</h3>
        </Card>
      </div>
    );
  }

  const activeRequirements = (requirements || []).filter((r) => r.is_active);

  return (
    <div className="space-y-6">
      <Link to="/services" className="inline-flex items-center text-secondary-600 hover:text-secondary-900">
        <ArrowLeft className="w-4 h-4 mr-2" />
        {t('serviceDirectory')}
      </Link>

      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <h1 className="text-2xl font-bold text-secondary-900">{service.name}</h1>
            <Badge variant={availabilityVariant[service.availability] || 'secondary'}>
              {t(availabilityLabelKey[service.availability] || 'unknownAvailability')}
            </Badge>
          </div>
          {service.name_en && <p className="text-secondary-500">{service.name_en}</p>}
          <div className="flex flex-wrap gap-2 mt-2 text-xs text-secondary-500">
            <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.category}</span>
            {service.service_code && <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.service_code}</span>}
            {service.department && <span className="px-2 py-0.5 bg-secondary-100 rounded">{service.department}</span>}
          </div>
        </div>
        <Link to="/requests/new" state={{ serviceId: service.id }}>
          <Button>
            <FileText className="w-4 h-4 mr-2" />
            {t('applyNow')}
          </Button>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {service.description && (
            <Card>
              <CardContent className="p-6">
                <h2 className="font-semibold text-secondary-900 mb-2">{t('serviceDescription')}</h2>
                <p className="text-secondary-600 text-sm whitespace-pre-line">{service.description}</p>
                {service.description_en && (
                  <p className="text-secondary-500 text-sm mt-2 whitespace-pre-line">{service.description_en}</p>
                )}
              </CardContent>
            </Card>
          )}

          {service.published_conditions && (
            <Card>
              <CardContent className="p-6">
                <h2 className="font-semibold text-secondary-900 mb-2">{t('publishedConditions')}</h2>
                <p className="text-secondary-600 text-sm whitespace-pre-line">{service.published_conditions}</p>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardContent className="p-6">
              <h2 className="font-semibold text-secondary-900 mb-4">{t('requirements')}</h2>
              {activeRequirements.length > 0 ? (
                <ul className="space-y-3">
                  {activeRequirements.map((req) => (
                    <li key={req.id} className="flex items-start gap-3">
                      {req.is_required ? (
                        <CheckCircle2 className="w-5 h-5 text-primary-600 flex-shrink-0 mt-0.5" />
                      ) : (
                        <Circle className="w-5 h-5 text-secondary-400 flex-shrink-0 mt-0.5" />
                      )}
                      <div>
                        <p className="text-sm font-medium text-secondary-900">
                          {req.title}
                          <span className="ml-2 text-xs text-secondary-500">
                            ({req.is_required ? t('required') : t('optional')})
                          </span>
                        </p>
                        {req.description && <p className="text-xs text-secondary-600 mt-0.5">{req.description}</p>}
                        {req.instructions && <p className="text-xs text-secondary-500 mt-0.5">{req.instructions}</p>}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-secondary-500">{t('noRequirements')}</p>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardContent className="p-6 space-y-3 text-sm">
              <h2 className="font-semibold text-secondary-900">{t('serviceDetails')}</h2>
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
              {service.contact_info && (
                <div className="pt-2 border-t border-secondary-200">
                  <p className="text-xs text-secondary-500 mb-1">{t('contactInformation')}</p>
                  <p className="text-secondary-700 whitespace-pre-line">{service.contact_info}</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}