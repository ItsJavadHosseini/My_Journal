import { useState } from 'react';
import { PageHeader } from '@/components/common/PageHeader';
import { AccountRequired } from '@/components/common/AccountRequired';
import { DateRangeFilter } from '@/components/common/DateRangeFilter';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { KpiCard } from '@/components/common/KpiCard';
import { PageLoader } from '@/components/common/PageLoader';
import { DrawdownChart } from '@/components/charts/DrawdownChart';
import { PnlBarChart } from '@/components/charts/PnlBarChart';
import { GroupStatTable } from '@/features/analytics/components/GroupStatTable';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useAccountContext } from '@/features/accounts/AccountContext';
import {
  useAnalyticsOverview,
  useDailyPnl,
  useDrawdown,
  useGroupedPerformance,
  useMonthlyPnl,
  usePnlSummary,
  useRiskMetrics,
  useRuleViolations,
} from '@/hooks/useAnalytics';
import { formatMonth, formatShortDay, resolveRange, type DateRangeValue } from '@/lib/dates';
import { formatMoney, formatNumber, formatPercent, pnlTone, toDecimal } from '@/lib/money';
import type { DateScope } from '@/lib/query-keys';
import type { GroupField } from '@/types/api';

interface TabProps {
  accountId: string;
  scope: DateScope;
  currency: string | null;
}

function signTone(value: string | null | undefined): 'default' | 'profit' | 'loss' {
  const decimal = toDecimal(value ?? null);
  if (!decimal || decimal.isZero()) return 'default';
  return decimal.isPositive() ? 'profit' : 'loss';
}

function OverviewTab({ accountId, scope, currency }: TabProps) {
  const overview = useAnalyticsOverview(accountId, scope);
  const pnl = usePnlSummary(accountId, scope);
  const drawdown = useDrawdown(accountId, scope);

  if (overview.isError) {
    return (
      <Card>
        <ErrorState error={overview.error} onRetry={() => void overview.refetch()} />
      </Card>
    );
  }

  const o = overview.data;

  return (
    <div className="space-y-4">
      <section aria-label="Overview metrics" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Net P&L"
          value={formatMoney(o?.net_pnl, currency, { signed: true })}
          tone={signTone(o?.net_pnl)}
          loading={overview.isLoading}
          hint={`${o?.trades_with_pnl ?? 0} trades with P&L`}
        />
        <KpiCard
          title="Win rate"
          value={formatPercent(o?.win_rate)}
          loading={overview.isLoading}
          hint={`${o?.winning_trades ?? 0}W · ${o?.losing_trades ?? 0}L · ${o?.breakeven_trades ?? 0}BE`}
        />
        <KpiCard
          title="Profit factor"
          value={formatNumber(o?.profit_factor)}
          loading={overview.isLoading}
          hint="Gross profit ÷ gross loss"
        />
        <KpiCard
          title="Expectancy"
          value={formatMoney(o?.expectancy, currency, { signed: true })}
          tone={signTone(o?.expectancy)}
          loading={overview.isLoading}
          hint="Average net P&L per trade"
        />
        <KpiCard
          title="Average win"
          value={formatMoney(o?.average_win, currency)}
          tone="profit"
          loading={overview.isLoading}
        />
        <KpiCard
          title="Average loss"
          value={formatMoney(o?.average_loss, currency)}
          tone="loss"
          loading={overview.isLoading}
        />
        <KpiCard
          title="Largest win"
          value={formatMoney(o?.largest_win, currency)}
          tone="profit"
          loading={overview.isLoading}
        />
        <KpiCard
          title="Largest loss"
          value={formatMoney(o?.largest_loss, currency)}
          tone="loss"
          loading={overview.isLoading}
        />
        <KpiCard
          title="Average realized R"
          value={formatNumber(o?.average_realized_r, { suffix: 'R' })}
          tone={signTone(o?.average_realized_r)}
          loading={overview.isLoading}
          hint={`${o?.trades_with_realized_r ?? 0} trades with R`}
        />
        <KpiCard
          title="Total realized R"
          value={formatNumber(o?.total_realized_r, { suffix: 'R' })}
          tone={signTone(o?.total_realized_r)}
          loading={overview.isLoading}
        />
        <KpiCard
          title="Max drawdown"
          value={formatMoney(o?.max_drawdown, currency)}
          tone={signTone(o?.max_drawdown) === 'default' ? 'default' : 'loss'}
          loading={overview.isLoading}
          hint={
            o?.max_drawdown_percentage != null ? formatPercent(o.max_drawdown_percentage) : 'Peak to trough'
          }
        />
        <KpiCard
          title="Consecutive streaks"
          value={o ? `${o.max_consecutive_wins}W / ${o.max_consecutive_losses}L` : '—'}
          loading={overview.isLoading}
          hint="Longest win and loss streaks"
        />
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>P&amp;L summary</CardTitle>
            <CardDescription>Gross, costs and net result for the selected period.</CardDescription>
          </CardHeader>
          <CardContent>
            {pnl.isLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : pnl.isError ? (
              <ErrorState compact error={pnl.error} onRetry={() => void pnl.refetch()} />
            ) : pnl.data ? (
              <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                <div>
                  <dt className="text-xs text-muted-fg">Trades</dt>
                  <dd className="mt-0.5 font-medium text-fg tabular-nums">{pnl.data.trades}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Net P&amp;L</dt>
                  <dd className={`mt-0.5 font-medium tabular-nums ${pnlTone(pnl.data.net_pnl)}`}>
                    {formatMoney(pnl.data.net_pnl, currency, { signed: true })}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Gross profit</dt>
                  <dd className="mt-0.5 font-medium text-profit tabular-nums">
                    {formatMoney(pnl.data.gross_profit, currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Gross loss</dt>
                  <dd className="mt-0.5 font-medium text-loss tabular-nums">
                    {formatMoney(pnl.data.gross_loss, currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Commission</dt>
                  <dd className="mt-0.5 font-medium text-fg tabular-nums">
                    {formatMoney(pnl.data.total_commission, currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Swap</dt>
                  <dd className="mt-0.5 font-medium text-fg tabular-nums">
                    {formatMoney(pnl.data.total_swap, currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Other fees</dt>
                  <dd className="mt-0.5 font-medium text-fg tabular-nums">
                    {formatMoney(pnl.data.total_other_fees, currency)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-fg">Expectancy</dt>
                  <dd className={`mt-0.5 font-medium tabular-nums ${pnlTone(pnl.data.expectancy)}`}>
                    {formatMoney(pnl.data.expectancy, currency, { signed: true })}
                  </dd>
                </div>
              </dl>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Drawdown</CardTitle>
            <CardDescription>Equity decline from the running peak.</CardDescription>
          </CardHeader>
          <CardContent>
            {drawdown.isLoading ? (
              <Skeleton className="h-48 w-full" />
            ) : drawdown.isError ? (
              <ErrorState compact error={drawdown.error} onRetry={() => void drawdown.refetch()} />
            ) : (
              <>
                <DrawdownChart points={drawdown.data?.curve ?? []} currency={currency} height={190} />
                {drawdown.data ? (
                  <dl className="mt-3 grid grid-cols-3 gap-3 border-t border-line pt-3 text-xs">
                    <div>
                      <dt className="text-muted-fg">Max drawdown</dt>
                      <dd className="mt-0.5 font-medium text-fg tabular-nums">
                        {formatMoney(drawdown.data.max_drawdown, currency)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-muted-fg">Max %</dt>
                      <dd className="mt-0.5 font-medium text-fg tabular-nums">
                        {formatPercent(drawdown.data.max_drawdown_percentage)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-muted-fg">Current</dt>
                      <dd className="mt-0.5 font-medium text-fg tabular-nums">
                        {formatMoney(drawdown.data.current_drawdown, currency)}
                      </dd>
                    </div>
                  </dl>
                ) : null}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

const GROUP_OPTIONS: Array<{ value: GroupField; label: string }> = [
  { value: 'symbol', label: 'Symbol' },
  { value: 'direction', label: 'Direction' },
  { value: 'strategy', label: 'Strategy' },
  { value: 'setup', label: 'Setup' },
  { value: 'session', label: 'Session' },
  { value: 'weekday', label: 'Weekday' },
];

function BreakdownTab({ accountId, scope, currency }: TabProps) {
  const [field, setField] = useState<GroupField>('symbol');
  const grouped = useGroupedPerformance(field, accountId, scope);
  const label = GROUP_OPTIONS.find((option) => option.value === field)?.label ?? 'Group';

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>Performance breakdown</CardTitle>
          <CardDescription>Grouped stats for closed trades in the selected period.</CardDescription>
        </div>
        <Select
          aria-label="Group by"
          value={field}
          onChange={(event) => setField(event.target.value as GroupField)}
          className="w-40"
        >
          {GROUP_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              By {option.label.toLowerCase()}
            </option>
          ))}
        </Select>
      </CardHeader>
      <CardContent className="px-0 pb-0">
        {grouped.isLoading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton key={index} className="h-8 w-full" />
            ))}
          </div>
        ) : grouped.isError ? (
          <div className="p-4">
            <ErrorState compact error={grouped.error} onRetry={() => void grouped.refetch()} />
          </div>
        ) : (
          <GroupStatTable stats={grouped.data ?? []} currency={currency} groupLabel={label} />
        )}
      </CardContent>
    </Card>
  );
}

function PeriodsTab({ accountId, scope, currency }: TabProps) {
  const daily = useDailyPnl(accountId, scope);
  const monthly = useMonthlyPnl(accountId, scope);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Daily net P&amp;L</CardTitle>
          <CardDescription>Net result for each day with closed trades.</CardDescription>
        </CardHeader>
        <CardContent>
          {daily.isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : daily.isError ? (
            <ErrorState compact error={daily.error} onRetry={() => void daily.refetch()} />
          ) : (
            <PnlBarChart
              data={(daily.data ?? []).map((point) => ({
                label: formatShortDay(point.period),
                value: point.net_pnl,
              }))}
              currency={currency}
              height={260}
            />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Monthly net P&amp;L</CardTitle>
          <CardDescription>Net result for each month with closed trades.</CardDescription>
        </CardHeader>
        <CardContent>
          {monthly.isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : monthly.isError ? (
            <ErrorState compact error={monthly.error} onRetry={() => void monthly.refetch()} />
          ) : (
            <PnlBarChart
              data={(monthly.data ?? []).map((point) => ({
                label: formatMonth(point.period),
                value: point.net_pnl,
              }))}
              currency={currency}
              height={260}
            />
          )}
        </CardContent>
      </Card>

      {(monthly.data ?? []).length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Monthly detail</CardTitle>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            <TableWrap>
              <Table>
                <THead>
                  <TR>
                    <TH>Month</TH>
                    <TH>Trades</TH>
                    <TH>Net P&amp;L</TH>
                    <TH>Cumulative P&amp;L</TH>
                  </TR>
                </THead>
                <TBody>
                  {(monthly.data ?? []).map((point) => (
                    <TR key={point.period}>
                      <TD className="font-medium text-fg">{formatMonth(point.period)}</TD>
                      <TD className="tabular-nums">{point.trades}</TD>
                      <TD className={`tabular-nums ${pnlTone(point.net_pnl)}`}>
                        {formatMoney(point.net_pnl, currency, { signed: true })}
                      </TD>
                      <TD className={`tabular-nums ${pnlTone(point.cumulative_pnl)}`}>
                        {formatMoney(point.cumulative_pnl, currency, { signed: true })}
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </TableWrap>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function RiskTab({ accountId, scope, currency }: TabProps) {
  const risk = useRiskMetrics(accountId, scope);

  if (risk.isError) {
    return (
      <Card>
        <ErrorState error={risk.error} onRetry={() => void risk.refetch()} />
      </Card>
    );
  }

  const r = risk.data;

  return (
    <div className="space-y-4">
      <section aria-label="Risk metrics" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Trades with risk data"
          value={r ? String(r.trades_with_risk) : '—'}
          loading={risk.isLoading}
          hint="Stop loss or initial risk recorded"
        />
        <KpiCard
          title="Total initial risk"
          value={formatMoney(r?.total_initial_risk, currency)}
          loading={risk.isLoading}
        />
        <KpiCard
          title="Average initial risk"
          value={formatMoney(r?.average_initial_risk, currency)}
          loading={risk.isLoading}
        />
        <KpiCard
          title="Average risk %"
          value={formatPercent(r?.average_risk_percentage)}
          loading={risk.isLoading}
        />
        <KpiCard
          title="Average planned RR"
          value={formatNumber(r?.average_planned_reward_risk)}
          loading={risk.isLoading}
        />
        <KpiCard
          title="Average realized R"
          value={formatNumber(r?.average_realized_r, { suffix: 'R' })}
          tone={signTone(r?.average_realized_r)}
          loading={risk.isLoading}
        />
        <KpiCard
          title="Best R multiple"
          value={formatNumber(r?.best_r_multiple, { suffix: 'R' })}
          tone="profit"
          loading={risk.isLoading}
        />
        <KpiCard
          title="Worst R multiple"
          value={formatNumber(r?.worst_r_multiple, { suffix: 'R' })}
          tone="loss"
          loading={risk.isLoading}
        />
        <KpiCard
          title="Risk/reward violations"
          value={r ? String(r.risk_reward_violations) : '—'}
          tone={r && r.risk_reward_violations > 0 ? 'warning' : 'default'}
          loading={risk.isLoading}
          hint="Trades with unfavorable planned RR"
        />
        <KpiCard
          title="Open positions"
          value={r ? String(r.open_positions) : '—'}
          loading={risk.isLoading}
          hint={r ? `${r.open_positions_with_risk} with risk data` : undefined}
        />
      </section>
    </div>
  );
}

function ViolationsTab({ accountId, scope }: TabProps) {
  const violations = useRuleViolations(accountId, scope);

  if (violations.isError) {
    return (
      <Card>
        <ErrorState error={violations.error} onRetry={() => void violations.refetch()} />
      </Card>
    );
  }

  const v = violations.data;

  return (
    <div className="space-y-4">
      <section
        aria-label="Rule violation metrics"
        className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5"
      >
        <KpiCard
          title="Journal entries"
          value={v ? String(v.journal_entries) : '—'}
          loading={violations.isLoading}
        />
        <KpiCard
          title="Trades with violations"
          value={v ? String(v.trades_with_violations) : '—'}
          tone={v && v.trades_with_violations > 0 ? 'warning' : 'default'}
          loading={violations.isLoading}
        />
        <KpiCard
          title="Violation rate"
          value={formatPercent(v?.violation_rate)}
          loading={violations.isLoading}
        />
        <KpiCard
          title="Total violations"
          value={v ? String(v.total_violations) : '—'}
          loading={violations.isLoading}
        />
        <KpiCard title="Most common rule" value={v?.most_common_rule ?? '—'} loading={violations.isLoading} />
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Rule violations</CardTitle>
          <CardDescription>Rules broken in journal entries for closed trades in this period.</CardDescription>
        </CardHeader>
        <CardContent className="px-0 pb-0">
          {violations.isLoading ? (
            <div className="space-y-2 p-4">
              {Array.from({ length: 4 }, (_, index) => (
                <Skeleton key={index} className="h-8 w-full" />
              ))}
            </div>
          ) : (v?.violations ?? []).length === 0 ? (
            <EmptyState
              title="No rule violations recorded"
              description="Add rule violations in a trade's journal entry to see them here."
            />
          ) : (
            <TableWrap>
              <Table>
                <THead>
                  <TR>
                    <TH>Rule</TH>
                    <TH>Trades</TH>
                    <TH>Count</TH>
                  </TR>
                </THead>
                <TBody>
                  {(v?.violations ?? []).map((item) => (
                    <TR key={item.rule}>
                      <TD className="font-medium text-fg">{item.rule}</TD>
                      <TD className="tabular-nums">{item.trades}</TD>
                      <TD className="tabular-nums">{item.count}</TD>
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

export function AnalyticsPage() {
  const { selectedAccountId, selectedAccount, isLoading: accountsLoading } = useAccountContext();
  const [range, setRange] = useState<DateRangeValue>({ preset: 'all' });

  const resolved = resolveRange(range);
  const invalidCustom =
    range.preset === 'custom' &&
    Boolean(range.startDate && range.endDate && range.startDate >= range.endDate);
  const scope: DateScope = invalidCustom
    ? {}
    : { start_date: resolved.startDate, end_date: resolved.endDate };

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;

  if (!selectedAccountId) {
    return (
      <>
        <PageHeader title="Analytics" />
        <AccountRequired message="Select or create an account to see its analytics." />
      </>
    );
  }

  const currency = selectedAccount?.currency ?? null;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Analytics"
        description={`Performance for ${selectedAccount?.name ?? 'the selected account'}. Analytics filters are account and date range only; use Trades for symbol or direction filters.`}
        actions={<DateRangeFilter value={range} onChange={setRange} />}
      />

      <Tabs defaultValue="overview">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="breakdown">Breakdown</TabsTrigger>
          <TabsTrigger value="periods">Daily / Monthly</TabsTrigger>
          <TabsTrigger value="risk">Risk</TabsTrigger>
          <TabsTrigger value="violations">Rule violations</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <OverviewTab accountId={selectedAccountId} scope={scope} currency={currency} />
        </TabsContent>
        <TabsContent value="breakdown">
          <BreakdownTab accountId={selectedAccountId} scope={scope} currency={currency} />
        </TabsContent>
        <TabsContent value="periods">
          <PeriodsTab accountId={selectedAccountId} scope={scope} currency={currency} />
        </TabsContent>
        <TabsContent value="risk">
          <RiskTab accountId={selectedAccountId} scope={scope} currency={currency} />
        </TabsContent>
        <TabsContent value="violations">
          <ViolationsTab accountId={selectedAccountId} scope={scope} currency={currency} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
