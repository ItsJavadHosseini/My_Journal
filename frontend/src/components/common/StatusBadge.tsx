import { Badge } from '@/components/ui/badge';

const TRADE_STATUS_VARIANT = {
  planned: 'primary',
  open: 'warning',
  closed: 'neutral',
  cancelled: 'danger',
} as const;

const ACCOUNT_STATUS_VARIANT = {
  active: 'success',
  paused: 'warning',
  passed: 'primary',
  breached: 'danger',
  closed: 'neutral',
} as const;

export function TradeStatusBadge({ status }: { status: string }) {
  const variant = TRADE_STATUS_VARIANT[status as keyof typeof TRADE_STATUS_VARIANT] ?? 'neutral';
  return <Badge variant={variant}>{status.charAt(0).toUpperCase() + status.slice(1)}</Badge>;
}

export function AccountStatusBadge({ status }: { status: string }) {
  const variant = ACCOUNT_STATUS_VARIANT[status as keyof typeof ACCOUNT_STATUS_VARIANT] ?? 'neutral';
  return <Badge variant={variant}>{status.charAt(0).toUpperCase() + status.slice(1)}</Badge>;
}

export function DirectionBadge({ direction }: { direction: string }) {
  const isBuy = direction.toUpperCase() === 'BUY';
  return (
    <Badge variant={isBuy ? 'success' : 'danger'} className="font-semibold uppercase">
      {direction}
    </Badge>
  );
}
