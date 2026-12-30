import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Bell, Check, Mail, AlertCircle, Info, Clock, ChevronRight } from 'lucide-react';
import { api, Notification } from '../../services/api';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useLanguage } from '../../contexts/LanguageContext';
import { clsx } from 'clsx';

export default function BeneficiaryNotifications() {
  const { t } = useLanguage();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<'all' | 'unread' | 'read'>('all');

  const { data: notifications, isLoading } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => api.listNotifications(),
  });

  const markRead = useMutation({
    mutationFn: (id: number) => api.markNotificationRead(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const markAllRead = useMutation({
    mutationFn: async () => {
      const unread = notifications?.filter(n => !n.is_read) || [];
      await Promise.all(unread.map(n => api.markNotificationRead(n.id)));
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  if (isLoading) {
    return <LoadingSpinner size="lg" />;
  }

  const allNotifications = notifications || [];
  const filteredNotifications = filter === 'all' 
    ? allNotifications 
    : filter === 'unread' 
      ? allNotifications.filter(n => !n.is_read)
      : allNotifications.filter(n => n.is_read);

  const unreadCount = allNotifications.filter(n => !n.is_read).length;

  const getIcon = (type: string) => {
    switch (type) {
      case 'info': return <Info className="w-5 h-5 text-blue-600" />;
      case 'warning': return <AlertCircle className="w-5 h-5 text-yellow-600" />;
      case 'success': return <Check className="w-5 h-5 text-green-600" />;
      default: return <Bell className="w-5 h-5 text-primary-600" />;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-secondary-900">{t('notifications')}</h1>
          <p className="text-secondary-500">{t('notificationsDescription')}</p>
        </div>
        {unreadCount > 0 && (
          <Button variant="secondary" size="sm" onClick={() => markAllRead.mutate()} loading={markAllRead.isPending}>
            <Check className="w-4 h-4 mr-2" />
            {t('markAllRead', { count: unreadCount })}
          </Button>
        )}
      </div>

      {/* Filter Tabs */}
      <div className="flex gap-2 border-b border-secondary-200">
        {['all', 'unread', 'read'].map((f) => (
          <button
            key={f}
            className={clsx(
              'pb-3 px-4 border-b-2 font-medium text-sm transition-colors',
              filter === f ? 'border-primary-600 text-primary-600' : 'border-transparent text-secondary-500 hover:text-secondary-700'
            )}
            onClick={() => setFilter(f as 'all' | 'unread' | 'read')}
          >
            {t(f === 'all' ? 'all' : f === 'unread' ? 'unread' : 'read')}
            {f === 'unread' && unreadCount > 0 && (
              <span className="ml-2 px-2 py-0.5 text-xs bg-primary-100 text-primary-600 rounded-full">{unreadCount}</span>
            )}
          </button>
        ))}
      </div>

      {/* Notifications List */}
      {filteredNotifications.length > 0 ? (
        <div className="space-y-3">
          {filteredNotifications.map((notification) => (
            <Card key={notification.id} className={clsx('hover:shadow-md transition-shadow', !notification.is_read ? 'border-primary-200 bg-primary-50' : '')}>
              <CardContent className="p-4">
                <div className="flex gap-4">
                  <div className="w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 bg-secondary-100">
                    {getIcon(notification.type)}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1">
                        <h3 className={clsx('font-medium', !notification.is_read ? 'text-secondary-900' : 'text-secondary-700')}>
                          {t('locale') === 'ar' && notification.title_en ? notification.title_en : notification.title}
                        </h3>
                        <p className={clsx('text-sm mt-1', !notification.is_read ? 'text-secondary-700' : 'text-secondary-600')}>
                          {t('locale') === 'ar' && notification.message_en ? notification.message_en : notification.message}
                        </p>
                        <p className="text-xs text-secondary-400 mt-2">
                          {new Date(notification.created_at).toLocaleString()}
                        </p>
                      </div>
                      {!notification.is_read && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-8"
                          onClick={() => markRead.mutate(notification.id)}
                          loading={markRead.isPending}
                        >
                          <Check className="w-4 h-4" />
                        </Button>
                      )}
                    </div>
                    {notification.reference_type && notification.reference_id && (
                      <div className="mt-3 pt-3 border-t border-secondary-200">
                        <Link 
                          to={`/${notification.reference_type === 'assistance_request' ? 'requests' : 'worker/cases'}/${notification.reference_id}`}
                          className="text-sm text-primary-600 hover:text-primary-700 flex items-center gap-1"
                        >
                          {t('viewRelated')}
                          <ChevronRight className="w-3 h-3" />
                        </Link>
                      </div>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="text-center py-12">
          <Bell className="w-12 h-12 mx-auto text-secondary-300 mb-4" />
          <h3 className="text-lg font-medium text-secondary-900 mb-2">{t('noNotifications')}</h3>
          <p className="text-secondary-500">{t('noNotificationsDescription')}</p>
        </Card>
      )}
    </div>
  );
}