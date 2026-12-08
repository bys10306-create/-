import { HTMLAttributes, forwardRef } from 'react';

interface ProgressProps extends HTMLAttributes<HTMLDivElement> {
  value: number;
  max?: number;
  size?: 'sm' | 'md' | 'lg';
  showLabel?: boolean;
  variant?: 'default' | 'success' | 'warning' | 'danger';
}

export const Progress = forwardRef<HTMLDivElement, ProgressProps>(
  ({ value, max = 100, size = 'md', showLabel = false, variant = 'default', className = '', ...props }, ref) => {
    const percentage = Math.min(Math.max((value / max) * 100, 0), 100);

    const sizeClasses = {
      sm: 'h-1',
      md: 'h-2',
      lg: 'h-3',
    };

    const variantClasses = {
      default: 'bg-royal',
      success: 'bg-green-600',
      warning: 'bg-yellow-600',
      danger: 'bg-red-600',
    };

    return (
      <div ref={ref} className={className} {...props}>
        <div className={`w-full ${sizeClasses[size]} bg-royal-deep/10 rounded-full overflow-hidden`}>
          <div
            className={`${variantClasses[variant]} h-full rounded-full transition-all duration-300 ease-out`}
            style={{ width: `${percentage}%` }}
            role="progressbar"
            aria-valuenow={value}
            aria-valuemin={0}
            aria-valuemax={max}
            aria-label={`التقدم: ${Math.round(percentage)}%`}
          />
        </div>
        {showLabel && (
          <div className="flex justify-between text-xs text-muted mt-1">
            <span>0%</span>
            <span>{Math.round(percentage)}%</span>
            <span>{max}%</span>
          </div>
        )}
      </div>
    );
  }
);

Progress.displayName = 'Progress';

interface StepProgressProps {
  steps: { label: string; completed: boolean; current?: boolean }[];
  className?: string;
}

export function StepProgress({ steps, className = '' }: StepProgressProps) {
  return (
    <div className={`flex items-center ${className}`}>
      {steps.map((step, index) => (
        <div key={index} className="flex flex-col items-center relative">
          <div
            className={`w-8 h-8 rounded-full border-2 flex items-center justify-center text-sm font-medium transition-all ${
              step.completed
                ? 'bg-royal border-royal text-white'
                : step.current
                ? 'bg-pure border-royal text-royal'
                : 'bg-pure border-royal-deep/20 text-muted'
            }`}
          >
            {step.completed ? (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            ) : (
              index + 1
            )}
          </div>
          <span className={`mt-2 text-xs text-center w-24 ${
            step.completed || step.current ? 'text-royal-deep font-medium' : 'text-muted'
          }`}>
            {step.label}
          </span>
          {index < steps.length - 1 && (
            <div
              className={`absolute top-4 left-1/2 w-full h-1 -ml-1/2 ${
                step.completed ? 'bg-royal' : 'bg-royal-deep/10'
              }`}
              style={{ width: '100%' }}
            />
          )}
        </div>
      ))}
    </div>
  );
}