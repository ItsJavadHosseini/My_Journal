import { useId } from 'react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { EmptyState } from '@/components/common/EmptyState';
import { chartTooltipStyle } from '@/components/charts/ChartContainer';
import { formatCompact, formatMoney } from '@/lib/money';
import { formatDate } from '@/lib/dates';
import type { DrawdownPoint } from '@/types/api';

interface Row {
  label: string;
  value: number;
  raw: string | null;
}

export interface DrawdownChartProps {
  points: DrawdownPoint[];
  currency?: string | null;
  height?: number;
}

/** Drawdown curve from `/analytics/drawdown`; values are plotted as returned by the API. */
export function DrawdownChart({ points, currency, height = 240 }: DrawdownChartProps) {
  const gradientId = `drawdown-${useId().replace(/:/g, '')}`;

  const rows: Row[] = points
    .filter((point) => point.drawdown !== null)
    .map((point) => ({
      label: formatDate(point.timestamp),
      value: Number(point.drawdown ?? 0),
      raw: point.drawdown,
    }));

  if (rows.length === 0) {
    return (
      <div style={{ height }}>
        <EmptyState
          title="No drawdown data"
          description="Drawdown is calculated from closed trades in the selected period."
        />
      </div>
    );
  }

  return (
    <div style={{ height }} role="img" aria-label="Drawdown chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--danger)" stopOpacity={0.05} />
              <stop offset="100%" stopColor="var(--danger)" stopOpacity={0.25} />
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
            tickFormatter={(value) => formatCompact(Number(value), currency)}
          />
          <Tooltip
            contentStyle={chartTooltipStyle}
            labelStyle={{ color: 'var(--foreground)', fontWeight: 600 }}
            formatter={(_value, _name, item) => [
              formatMoney((item?.payload as Row | undefined)?.raw ?? null, currency),
              'Drawdown',
            ]}
          />
          <Area
            type="monotone"
            dataKey="value"
            stroke="var(--danger)"
            strokeWidth={1.5}
            fill={`url(#${gradientId})`}
            dot={false}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
