import { EmptyState } from '@/components/common/EmptyState';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { formatMoney, formatNumber, formatPercent, pnlTone } from '@/lib/money';
import type { GroupStat } from '@/types/api';

export interface GroupStatTableProps {
  stats: GroupStat[];
  currency?: string | null;
  groupLabel?: string;
  emptyTitle?: string;
  emptyDescription?: string;
  /** Fewer columns, for half-width dashboard cards. */
  compact?: boolean;
}

/** Performance breakdown table for `/analytics/by-*` results. */
export function GroupStatTable({
  stats,
  currency,
  groupLabel = 'Group',
  emptyTitle = 'No data',
  emptyDescription = 'No closed trades in this period for the selected account.',
  compact = false,
}: GroupStatTableProps) {
  if (stats.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  return (
    <TableWrap>
      <Table>
        <THead>
          <TR>
            <TH>{groupLabel}</TH>
            <TH>Trades</TH>
            <TH>Win rate</TH>
            <TH>Net P&amp;L</TH>
            <TH>Avg P&amp;L</TH>
            {compact ? null : <TH>Profit factor</TH>}
            {compact ? null : <TH>Realized R</TH>}
          </TR>
        </THead>
        <TBody>
          {stats.map((stat) => (
            <TR key={stat.key} className="hover:bg-hover/60">
              <TD className="font-medium text-fg">{stat.key}</TD>
              <TD className="tabular-nums">{stat.trades}</TD>
              <TD className="tabular-nums">{formatPercent(stat.win_rate, { decimals: 1 })}</TD>
              <TD className={`font-medium tabular-nums ${pnlTone(stat.net_pnl)}`}>
                {formatMoney(stat.net_pnl, currency, { signed: true })}
              </TD>
              <TD className={`tabular-nums ${pnlTone(stat.average_pnl)}`}>
                {formatMoney(stat.average_pnl, currency, { signed: true })}
              </TD>
              {compact ? null : <TD className="tabular-nums">{formatNumber(stat.profit_factor)}</TD>}
              {compact ? null : (
                <TD className="tabular-nums">{formatNumber(stat.total_realized_r, { suffix: 'R' })}</TD>
              )}
            </TR>
          ))}
        </TBody>
      </Table>
    </TableWrap>
  );
}
