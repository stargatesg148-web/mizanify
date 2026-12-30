import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FolderOpen, ExternalLink, Clock, DollarSign, FileText, Shield } from 'lucide-react';
import { api, Service } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

export default function BeneficiaryServices() {
  const { t } = useLanguage();

  const { data: services, isLoading } = useQuery({
    queryKey: ['services'],
    queryFn: () => api.listServices({ is_active: true }),
  });

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  const activeServices = services?.filter(s => s.is_active) || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-secondary-900">{t('availableServices')}</h1>
        <p className="text-secondary-500 mt-1">{t('servicesDescription')}</p>
      </div>

      {activeServices.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {activeServices.map((service) => (
            <Card key={service.id} className="hover:shadow-md transition-shadow h-full">
              <CardContent className="p-6">
                <div className="flex items-start justify-between gap-4 mb-4">
                  <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center flex-shrink-0">
                    <FolderOpen className="w-6 h-6 text-primary-600" />
                  </div>
                  <Badge variant="secondary">{service.category}</Badge>
                </div>
                
                <h3 className="text-lg font-semibold text-secondary-900 mb-2">{service.name}</h3>
                {service.name_en && <p className="text-sm text-secondary-500 mb-3">{service.name_en}</p>}
                
                {service.description && (
                  <p className="text-secondary-600 text-sm mb-4 line-clamp-3">{service.description}</p>
                )}

                <div className="space-y-2 mb-4 text-sm">
                  {service.max_amount && (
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

                {service.eligibility_criteria && (
                  <div className="mb-4 p-3 bg-secondary-50 rounded-lg">
                    <h4 className="text-xs font-medium text-secondary-700 mb-1">{t('eligibility')}</h4>
                    <p className="text-xs text-secondary-600 line-clamp-2">{service.eligibility_criteria}</p>
                  </div>
                )}

                <Link to="/requests/new" className="block" state={{ serviceId: service.id }}>
                  <Button className="w-full" variant="outline">
                    <FileText className="w-4 h-4 mr-2" />
                    {t('applyNow')}
                  </Button>
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="text-center py-12">
          <FolderOpen className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noServicesAvailable')}</h3>
          <p className="text-secondary-500">{t('noServicesDescription')}</p>
        </Card>
      )}
    </div>
  );
}