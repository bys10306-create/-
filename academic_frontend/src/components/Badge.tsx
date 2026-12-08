import { HTMLAttributes, forwardRef } from 'react';

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'primary' | 'gold' | 'royal';
  size?: 'sm' | 'md';
  dot?: boolean;
}

export const Badge = forwardRef<HTMLSpanElement, BadgeProps>(
  ({ variant = 'default', size = 'md', dot, children, className = '', ...props }, ref) => {
    const variantClasses = {
      default: 'bg-ivoryWarm text-royal-deep/80 border border-royal-deep/10',
      success: 'bg-emerald-50 text-emerald-700 border border-emerald-200',
      warning: 'bg-gold-champagne text-gold-dark border border-gold/40',
      danger: 'bg-red-50 text-red-700 border border-red-200',
      info: 'bg-royal-tint text-royal border border-royal/20',
      primary: 'bg-royal-deep text-pure border border-royal',
      gold: 'bg-gold-champagne text-gold-dark border border-gold/50',
      royal: 'bg-royal-tint text-royal border border-royal/20',
    };

    const sizeClasses = {
      sm: 'px-2 py-0.5 text-[10px]',
      md: 'px-2.5 py-0.5 text-xs',
    };

    return (
      <span
        ref={ref}
        className={`inline-flex items-center gap-1.5 rounded-full font-semibold ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
        {...props}
      >
        {dot && <span className="w-1.5 h-1.5 rounded-full bg-current" />}
        {children}
      </span>
    );
  }
);

Badge.displayName = 'Badge';
