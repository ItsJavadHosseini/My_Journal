import type { HTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

type Variant = 'neutral' | 'primary' | 'success' | 'danger' | 'warning' | 'outline';

const variants: Record<Variant, string> = {
  neutral: 'bg-muted text-muted-fg',
  primary: 'bg-primary-soft text-primary',
  success: 'bg-profit-soft text-profit',
  danger: 'bg-loss-soft text-loss',
  warning: 'bg-warning-soft text-warning',
  outline: 'border border-line text-muted-fg',
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: Variant;
}

export function Badge({ className, variant = 'neutral', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap',
        variants[variant],
        className,
      )}
      {...props}
    />
  );
}
