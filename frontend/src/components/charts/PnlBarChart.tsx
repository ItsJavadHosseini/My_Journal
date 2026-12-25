import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { EmptyState } from '@/components/common/EmptyState';
import { chartTooltipStyle } from '@/components/charts/ChartContainer';
import { formatCompact, formatMoney } from '@/lib/money';

export interface PnlBarDatum {
  label: string;
  /** Decimal string from the API, or null when there is no value. */
  value: string | null;
}

interface Row {
  label: string;
  value: number;
  raw: string | null;
}

export interface PnlBarChartProps {
  data: PnlBarDatum[];
  currency?: string | null;
  height?: number;
  emptyTitle?: string;
  emptyDescription?: string;
}

/** Net P&L per period, colored green for profit and red for loss. */
export function PnlBarChart({
  data,
  currency,
  height = 260,
  emptyTitle = 'No data for this period',
  emptyDescription = 'Close trades in the selected period to see net P&L here.',
}: PnlBarChartProps) {
  const rows: Row[] = data
    .filter((datum) => datum.value !== null)
    .map((datum) => ({
      label: datum.label,
      value: Number(datum.value ?? 0),
      raw: datum.value,
    }));

  if (rows.length === 0) {
    return (
      <div style={{ height }}>
        <EmptyState title={emptyTitle} description={emptyDescription} />
      </div>
    );
  }

  return (
    <div style={{ height }} role="img" aria-label="Net profit and loss bar chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="label"
            tickLine={false}
            axisLine={{ stroke: 'var(--chart-grid)' }}
            minTickGap={16}
            tickMargin={8}
          />
          <YAxis
            tickLine={false}
            axisLine={false}
            width={64}
            tickFormatter={(value) => formatCompact(Number(value), currency)}
          />
          <Tooltip
            cursor={{ fill: 'var(--surface-hover)', opacity: 0.6 }}
            contentStyle={chartTooltipStyle}
            labelStyle={{ color: 'var(--foreground)', fontWeight: 600 }}
            formatter={(_value, _name, item) => [
              formatMoney((item?.payload as Row | undefined)?.raw ?? null, currency),
              'Net P&L',
            ]}
          />
          <Bar dataKey="value" radius={[3, 3, 0, 0]} maxBarSize={44} isAnimationActive={false}>
            {rows.map((row, index) => (
              <Cell
                key={`${row.label}-${index}`}
                fill={row.value >= 0 ? 'var(--success)' : 'var(--danger)'}
                fillOpacity={0.85}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
