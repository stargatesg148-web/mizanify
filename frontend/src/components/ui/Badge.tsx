import { clsx } from 'clsx';

export interface BadgeProps {
  variant?: 'primary' | 'success' | 'warning' | 'danger' | 'secondary' | 'info';
  size?: 'sm' | 'md';
  className?: string;
  children: React.ReactNode;
}

export function Badge({ variant = 'secondary', size = 'md', className, children }: BadgeProps) {
  const variantClasses = {
    primary: 'bg-primary-100 text-primary-800',
    success: 'bg-green-100 text-green-800',
    warning: 'bg-yellow-100 text-yellow-800',
    danger: 'bg-red-100 text-red-800',
    secondary: 'bg-secondary-100 text-secondary-800',
    info: 'bg-blue-100 text-blue-800',
  };

  const sizeClasses = {
    sm: 'px-2 py-0.5 text-xs',
    md: 'px-2.5 py-0.5 text-sm',
  };

  return (
    <span
      className={clsx(
        'inline-flex items-center rounded-full font-medium',
        variantClasses[variant],
        sizeClasses[size],
        className
      )}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const statusConfig: Record<string, { label: string; variant: BadgeProps['variant'] }> = {
    draft: { label: 'Draft', variant: 'secondary' },
    submitted: { label: 'Submitted', variant: 'info' },
    under_verification: { label: 'Under Verification', variant: 'warning' },
    additional_info_required: { label: 'Additional Info Required', variant: 'warning' },
    under_human_review: { label: 'Under Human Review', variant: 'primary' },
    in_follow_up: { label: 'In Follow-up', variant: 'primary' },
    closed: { label: 'Closed', variant: 'success' },
    cancelled: { label: 'Cancelled', variant: 'danger' },
  };

  const config = statusConfig[status] || { label: status, variant: 'secondary' };
  
  return <Badge variant={config.variant}>{config.label}</Badge>;
}