import type { ReactNode } from 'react';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/cn';

export interface KpiDelta {
  /** Already formatted change, e.g. "+$120.00". */
  label: string;
  direction: 'up' | 'down' | 'flat';
  /** Whether "up" is good (profit metrics) or bad (drawdown). */
  goodWhenUp?: boolean;
}

export interface KpiCardProps {
  title: string;
  value: string;
  hint?: string;
  icon?: ReactNode;
  tone?: 'default' | 'profit' | 'loss' | 'warning';
  delta?: KpiDelta | null;
  loading?: boolean;
}

const toneClasses: Record<NonNullable<KpiCardProps['tone']>, string> = {
  default: 'text-fg',
  profit: 'text-profit',
  loss: 'text-loss',
  warning: 'text-warning',
};

export function KpiCard({
  title,
  value,
  hint,
  icon,
  tone = 'default',
  delta,
  loading = false,
}: KpiCardProps) {
  const deltaGood =
    delta && delta.direction !== 'flat'
      ? delta.direction === 'up'
        ? delta.goodWhenUp !== false
        : delta.goodWhenUp === false
      : null;

  return (
    <Card className="p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium text-muted-fg">{title}</p>
        {icon ? (
          <span className="text-muted-fg" aria-hidden="true">
            {icon}
          </span>
        ) : null}
      </div>
      {loading ? (
        <Skeleton className="mt-2 h-7 w-28" />
      ) : (
        <p
          className={cn(
            'mt-1.5 truncate text-xl font-semibold tracking-tight tabular-nums',
            toneClasses[tone],
          )}
        >
          {value}
        </p>
      )}
      <div className="mt-1.5 flex min-h-4 flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]">
        {delta && !loading ? (
          <span
            className={cn(
              'inline-flex items-center gap-0.5 font-medium',
              deltaGood === null ? 'text-muted-fg' : deltaGood ? 'text-profit' : 'text-loss',
            )}
          >
            {delta.direction === 'up' ? (
              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
            ) : delta.direction === 'down' ? (
              <ArrowDownRight className="h-3 w-3" aria-hidden="true" />
            ) : (
              <Minus className="h-3 w-3" aria-hidden="true" />
            )}
            {delta.label}
          </span>
        ) : null}
        {hint ? <span className="text-muted-fg">{hint}</span> : null}
      </div>
    </Card>
  );
}
