import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Plus } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { AccountRequired } from '@/components/common/AccountRequired';
import { DateRangeFilter } from '@/components/common/DateRangeFilter';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { KpiCard, type KpiDelta } from '@/components/common/KpiCard';
import { PageLoader } from '@/components/common/PageLoader';
import { DirectionBadge, TradeStatusBadge } from '@/components/common/StatusBadge';
import { ChartContainer } from '@/components/charts/ChartContainer';
import { DrawdownChart } from '@/components/charts/DrawdownChart';
import { EquityCurveChart } from '@/components/charts/EquityCurveChart';
import { GroupStatTable } from '@/features/analytics/components/GroupStatTable';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useAccountStats, useEquityCurve } from '@/hooks/useAccounts';
import { useDrawdown, useGroupedPerformance } from '@/hooks/useAnalytics';
import { useRecentTrades } from '@/hooks/useTrades';
import { previousPeriod, resolveRange, formatDateTime, type DateRangeValue } from '@/lib/dates';
import { formatMoney, formatNumber, formatPercent, pnlTone, toDecimal } from '@/lib/money';
import type { DateScope } from '@/lib/query-keys';
import type { EquitySource } from '@/types/api';

function moneyDelta(
  current: string | null | undefined,
  previous: string | null | undefined,
  currency: string | null,
  goodWhenUp = true,
): KpiDelta | null {
  const a = toDecimal(current ?? null);
  const b = toDecimal(previous ?? null);
  if (!a || !b) return null;
  const diff = a.minus(b);
  return {
    label: `${formatMoney(diff.isZero() ? '0' : diff.toString(), currency, { signed: true })} vs prev. period`,
    direction: diff.isZero() ? 'flat' : diff.isPositive() ? 'up' : 'down',
    goodWhenUp,
  };
}

function percentDelta(
  current: string | null | undefined,
  previous: string | null | undefined,
  goodWhenUp = true,
): KpiDelta | null {
  const a = toDecimal(current ?? null);
  const b = toDecimal(previous ?? null);
  if (!a || !b) return null;
  const diff = a.minus(b);
  return {
    label: diff.isZero()
      ? '0.0% vs prev. period'
      : `${formatPercent(diff.toString(), { signed: true, decimals: 1 })} vs prev. period`,
    direction: diff.isZero() ? 'flat' : diff.isPositive() ? 'up' : 'down',
    goodWhenUp,
  };
}

function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-2 p-4">
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-8 w-full" />
      ))}
    </div>
  );
}

export function DashboardPage() {
  const { selectedAccountId, selectedAccount, isLoading: accountsLoading } = useAccountContext();
  const [range, setRange] = useState<DateRangeValue>({ preset: 'all' });
  const [curveSource, setCurveSource] = useState<EquitySource>('realized');

  const resolved = resolveRange(range);
  const invalidCustom =
    range.preset === 'custom' &&
    Boolean(range.startDate && range.endDate && range.startDate >= range.endDate);

  const scope: DateScope = invalidCustom
    ? {}
    : { start_date: resolved.startDate, end_date: resolved.endDate };

  const accountId = selectedAccountId;
  const currency = selectedAccount?.currency ?? null;

  const previousWindow = previousPeriod({ startDate: scope.start_date, endDate: scope.end_date });
  const stats = useAccountStats(accountId, scope);
  const previousStats = useAccountStats(
    previousWindow ? accountId : null,
    previousWindow ? { start_date: previousWindow.startDate, end_date: previousWindow.endDate } : {},
  );
  const curve = useEquityCurve(accountId, scope, curveSource);
  const drawdown = useDrawdown(accountId, scope);
  const recent = useRecentTrades(accountId, 5);
  const bySymbol = useGroupedPerformance('symbol', accountId, scope);
  const byDirection = useGroupedPerformance('direction', accountId, scope);

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;

  if (!accountId) {
    return (
      <>
        <PageHeader title="Dashboard" />
        <AccountRequired />
      </>
    );
  }

  const s = stats.data;
  const prev = previousStats.data;
  const netDecimal = toDecimal(s?.net_pnl ?? null);
  const netTone =
    !netDecimal || netDecimal.isZero() ? 'default' : netDecimal.isPositive() ? 'profit' : 'loss';
  const expectancyDecimal = toDecimal(s?.expectancy ?? null);
  const expectancyTone =
    !expectancyDecimal || expectancyDecimal.isZero()
      ? 'default'
      : expectancyDecimal.isPositive()
        ? 'profit'
        : 'loss';
  const ddDecimal = toDecimal(s?.max_drawdown ?? null);
  const hasDrawdown = Boolean(ddDecimal && !ddDecimal.isZero());

  return (
    <div className="space-y-5">
      <PageHeader
        title="Dashboard"
        description={`Account: ${selectedAccount?.name ?? '—'}. Previous-period change compares with the equal-length window before the selected range.`}
        actions={<DateRangeFilter value={range} onChange={setRange} />}
      />

      {stats.isError ? (
        <Card>
          <ErrorState error={stats.error} onRetry={() => void stats.refetch()} />
        </Card>
      ) : (
        <section
          aria-label="Key performance indicators"
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4"
        >
          <KpiCard
            title="Net P&L"
            value={formatMoney(s?.net_pnl, currency, { signed: true })}
            tone={netTone}
            loading={stats.isLoading}
            hint={`${s?.trades_with_pnl ?? 0} trades with P&L`}
            delta={previousWindow ? moneyDelta(s?.net_pnl, prev?.net_pnl, currency) : null}
          />
          <KpiCard
            title="Win rate"
            value={formatPercent(s?.win_rate)}
            loading={stats.isLoading}
            hint={`${s?.winning_trades ?? 0}W · ${s?.losing_trades ?? 0}L · ${s?.breakeven_trades ?? 0}BE`}
            delta={previousWindow ? percentDelta(s?.win_rate, prev?.win_rate) : null}
          />
          <KpiCard
            title="Profit factor"
            value={formatNumber(s?.profit_factor)}
            loading={stats.isLoading}
            hint="Gross profit ÷ gross loss"
          />
          <KpiCard
            title="Expectancy"
            value={formatMoney(s?.expectancy, currency, { signed: true })}
            tone={expectancyTone}
            loading={stats.isLoading}
            hint="Average net P&L per trade"
          />
          <KpiCard
            title="Balance"
            value={formatMoney(s?.balance, currency)}
            loading={stats.isLoading}
            hint="Realized balance"
            delta={previousWindow ? moneyDelta(s?.balance, prev?.balance, currency) : null}
          />
          <KpiCard
            title="Equity"
            value={formatMoney(s?.equity, currency)}
            loading={stats.isLoading}
            hint="Balance plus open trade P&L"
            delta={previousWindow ? moneyDelta(s?.equity, prev?.equity, currency) : null}
          />
          <KpiCard
            title="Max drawdown"
            value={formatMoney(s?.max_drawdown, currency)}
            tone={hasDrawdown ? 'loss' : 'default'}
            loading={stats.isLoading}
            hint={
              s?.max_drawdown_percentage != null
                ? `${formatPercent(s.max_drawdown_percentage)} from peak`
                : 'Peak to trough'
            }
            delta={
              previousWindow && hasDrawdown
                ? moneyDelta(s?.max_drawdown, prev?.max_drawdown, currency, false)
                : null
            }
          />
          <KpiCard
            title="Trades"
            value={s ? String(s.total_trades) : '—'}
            loading={stats.isLoading}
            hint={`${s?.open_trades ?? 0} open · ${s?.planned_trades ?? 0} planned · ${s?.cancelled_trades ?? 0} cancelled`}
          />
        </section>
      )}

      <section className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ChartContainer
          className="xl:col-span-2"
          title="Equity curve"
          description={
            curveSource === 'realized'
              ? 'Realized balance after each closed trade.'
              : 'Equity from recorded balance snapshots.'
          }
          action={
            <Select
              aria-label="Equity curve source"
              value={curveSource}
              onChange={(event) => setCurveSource(event.target.value as EquitySource)}
              className="w-42"
            >
              <option value="realized">Realized balance</option>
              <option value="snapshots">Balance snapshots</option>
            </Select>
          }
        >
          {curve.isLoading ? (
            <Skeleton className="h-70 w-full" />
          ) : curve.isError ? (
            <ErrorState error={curve.error} onRetry={() => void curve.refetch()} />
          ) : (
            <EquityCurveChart
              points={curve.data?.points ?? []}
              source={curveSource}
              currency={currency}
              height={280}
            />
          )}
        </ChartContainer>

        <ChartContainer title="Drawdown" description="Decline from the running peak of closed-trade equity.">
          {drawdown.isLoading ? (
            <Skeleton className="h-60 w-full" />
          ) : drawdown.isError ? (
            <ErrorState error={drawdown.error} onRetry={() => void drawdown.refetch()} />
          ) : (
            <DrawdownChart points={drawdown.data?.curve ?? []} currency={currency} height={240} />
          )}
          {drawdown.data ? (
            <dl className="mt-3 grid grid-cols-2 gap-3 border-t border-line pt-3 text-xs">
              <div>
                <dt className="text-muted-fg">Max drawdown</dt>
                <dd className="mt-0.5 font-medium text-fg tabular-nums">
                  {formatMoney(drawdown.data.max_drawdown, currency)}
                  {drawdown.data.max_drawdown_percentage != null
                    ? ` (${formatPercent(drawdown.data.max_drawdown_percentage)})`
                    : ''}
                </dd>
              </div>
              <div>
                <dt className="text-muted-fg">Current drawdown</dt>
                <dd className="mt-0.5 font-medium text-fg tabular-nums">
                  {formatMoney(drawdown.data.current_drawdown, currency)}
                  {drawdown.data.current_drawdown_percentage != null
                    ? ` (${formatPercent(drawdown.data.current_drawdown_percentage)})`
                    : ''}
                </dd>
              </div>
            </dl>
          ) : null}
        </ChartContainer>
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Performance by symbol</CardTitle>
            <CardDescription>Closed trades in the selected period.</CardDescription>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            {bySymbol.isLoading ? (
              <TableSkeleton rows={4} />
            ) : bySymbol.isError ? (
              <div className="p-4">
                <ErrorState compact error={bySymbol.error} onRetry={() => void bySymbol.refetch()} />
              </div>
            ) : (
              <GroupStatTable compact stats={bySymbol.data ?? []} currency={currency} groupLabel="Symbol" />
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Performance by direction</CardTitle>
            <CardDescription>Long versus short results.</CardDescription>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            {byDirection.isLoading ? (
              <TableSkeleton rows={4} />
            ) : byDirection.isError ? (
              <div className="p-4">
                <ErrorState compact error={byDirection.error} onRetry={() => void byDirection.refetch()} />
              </div>
            ) : (
              <GroupStatTable
                compact
                stats={byDirection.data ?? []}
                currency={currency}
                groupLabel="Direction"
              />
            )}
          </CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader className="flex-row items-center justify-between gap-3">
          <div>
            <CardTitle>Recent trades</CardTitle>
            <CardDescription>The five most recent trades for this account.</CardDescription>
          </div>
          <Button asChild variant="secondary" size="sm">
            <Link to="/trades">
              View all
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </CardHeader>
        <CardContent className="px-0 pb-0">
          {recent.isLoading ? (
            <TableSkeleton rows={5} />
          ) : recent.isError ? (
            <div className="p-4">
              <ErrorState compact error={recent.error} onRetry={() => void recent.refetch()} />
            </div>
          ) : !recent.data || recent.data.items.length === 0 ? (
            <EmptyState
              title="No trades yet"
              description="Add your first trade to start building your journal and analytics."
              action={
                <Button asChild size="sm">
                  <Link to="/trades/new">
                    <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                    New trade
                  </Link>
                </Button>
              }
            />
          ) : (
            <TableWrap>
              <Table>
                <THead>
                  <TR>
                    <TH>Entry time</TH>
                    <TH>Symbol</TH>
                    <TH>Direction</TH>
                    <TH>Status</TH>
                    <TH>Setup</TH>
                    <TH>Net P&amp;L</TH>
                  </TR>
                </THead>
                <TBody>
                  {recent.data.items.map((trade) => (
                    <TR key={trade.trade_id} className="hover:bg-hover/60">
                      <TD>
                        <Link
                          to={`/trades/${trade.trade_id}`}
                          className="font-medium text-primary hover:underline"
                        >
                          {formatDateTime(trade.entry_time)}
                        </Link>
                      </TD>
                      <TD className="font-medium text-fg">{trade.symbol}</TD>
                      <TD>
                        <DirectionBadge direction={trade.direction} />
                      </TD>
                      <TD>
                        <TradeStatusBadge status={trade.status} />
                      </TD>
                      <TD className="max-w-40 truncate text-muted-fg">{trade.setup_name ?? '—'}</TD>
                      <TD className={`font-medium tabular-nums ${pnlTone(trade.net_pnl)}`}>
                        {formatMoney(trade.net_pnl, currency, { signed: true })}
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </TableWrap>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
