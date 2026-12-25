import { useId } from 'react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { EmptyState } from '@/components/common/EmptyState';
import { chartTooltipStyle } from '@/components/charts/ChartContainer';
import { formatCompact, formatMoney } from '@/lib/money';
import { formatDate, formatDateTime } from '@/lib/dates';
import type { EquityCurvePoint, EquitySource } from '@/types/api';

interface Row {
  label: string;
  value: number;
  raw: string | null;
}

export interface EquityCurveChartProps {
  points: EquityCurvePoint[];
  source: EquitySource;
  currency?: string | null;
  height?: number;
}

/**
 * Balance curve from `/accounts/{id}/equity-curve`.
 * `realized` plots the closed-trade balance; `snapshots` plots recorded equity.
 */
export function EquityCurveChart({ points, source, currency, height = 280 }: EquityCurveChartProps) {
  const gradientId = `equity-${useId().replace(/:/g, '')}`;

  const rows: Row[] = points
    .map((point) => {
      const raw = source === 'snapshots' ? (point.equity ?? point.balance) : point.balance;
      const numeric = raw === null ? Number.NaN : Number(raw);
      return {
        label: source === 'snapshots' ? formatDateTime(point.timestamp) : formatDate(point.timestamp),
        value: Number.isFinite(numeric) ? numeric : 0,
        raw,
      };
    })
    .filter((row) => row.raw !== null);

  if (rows.length === 0) {
    return (
      <div style={{ height }}>
        <EmptyState
          title="No equity data yet"
          description={
            source === 'snapshots'
              ? 'Record a balance snapshot for this account to see the equity curve.'
              : 'Close a trade for this account to see the realized balance curve.'
          }
        />
      </div>
    );
  }

  return (
    <div style={{ height }} role="img" aria-label="Equity curve chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--primary)" stopOpacity={0.22} />
              <stop offset="100%" stopColor="var(--primary)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="label"
            tickLine={false}
            axisLine={{ stroke: 'var(--chart-grid)' }}
            minTickGap={28}
            tickMargin={8}
          />
          <YAxis
            tickLine={false}
            axisLine={false}
            width={64}
            domain={['auto', 'auto']}
            tickFormatter={(value) => formatCompact(Number(value), currency)}
          />
          <Tooltip
            contentStyle={chartTooltipStyle}
            labelStyle={{ color: 'var(--foreground)', fontWeight: 600 }}
            formatter={(_value, _name, item) => [
              formatMoney((item?.payload as Row | undefined)?.raw ?? null, currency),
              source === 'snapshots' ? 'Equity' : 'Balance',
            ]}
          />
          <Area
            type="monotone"
            dataKey="value"
            stroke="var(--primary)"
            strokeWidth={2}
            fill={`url(#${gradientId})`}
            dot={false}
            activeDot={{ r: 3 }}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
