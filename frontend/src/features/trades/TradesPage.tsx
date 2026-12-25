import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Download, FilterX, NotebookPen, Plus } from 'lucide-react';
import { toast } from 'sonner';
import { AccountRequired } from '@/components/common/AccountRequired';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { Pagination } from '@/components/common/Pagination';
import { DirectionBadge, TradeStatusBadge } from '@/components/common/StatusBadge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { FormField } from '@/components/ui/form-field';
import { Input, Select } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useTags } from '@/hooks/useTags';
import { useTrades } from '@/hooks/useTrades';
import { downloadBlob } from '@/lib/csv-download';
import { formatDateTime } from '@/lib/dates';
import { getErrorMessage } from '@/lib/errors';
import { formatMoney, formatNumber, pnlTone } from '@/lib/money';
import { csvService } from '@/services/csv';
import type { TradeListParams } from '@/services/trades';
import { TRADE_DIRECTIONS, TRADE_STATUSES } from '@/types/api';

const FILTER_KEYS = [
  'symbol',
  'direction',
  'status',
  'strategy_name',
  'setup_name',
  'session',
  'market',
  'tag',
  'start_date',
  'end_date',
  'profitable',
  'rule_violation',
  'min_net_pnl',
  'max_net_pnl',
] as const;

type FilterKey = (typeof FILTER_KEYS)[number];
type FilterValues = Record<FilterKey, string>;

const EMPTY_FILTERS: FilterValues = {
  symbol: '',
  direction: '',
  status: '',
  strategy_name: '',
  setup_name: '',
  session: '',
  market: '',
  tag: '',
  start_date: '',
  end_date: '',
  profitable: '',
  rule_violation: '',
  min_net_pnl: '',
  max_net_pnl: '',
};

const PAGE_SIZES = [20, 10, 50, 100];

export function TradesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { selectedAccountId, selectedAccount, isLoading: accountsLoading } = useAccountContext();
  const currency = selectedAccount?.currency ?? null;
  const tags = useTags();

  const filters = useMemo<FilterValues>(() => {
    const next = { ...EMPTY_FILTERS };
    for (const key of FILTER_KEYS) next[key] = searchParams.get(key) ?? '';
    return next;
  }, [searchParams]);

  const [draft, setDraft] = useState<FilterValues>(filters);
  useEffect(() => {
    setDraft(filters);
  }, [filters]);

  const rawPage = Number(searchParams.get('page') ?? '1');
  const page = Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1;
  const rawPageSize = Number(searchParams.get('page_size') ?? '20');
  const pageSize = PAGE_SIZES.includes(rawPageSize) ? rawPageSize : 20;

  const params = useMemo<TradeListParams>(() => {
    const next: TradeListParams = {
      account_id: selectedAccountId ?? undefined,
      page,
      page_size: pageSize,
    };
    if (filters.symbol) next.symbol = filters.symbol;
    if (filters.direction) next.direction = filters.direction;
    if (filters.status) next.status = filters.status;
    if (filters.strategy_name) next.strategy_name = filters.strategy_name;
    if (filters.setup_name) next.setup_name = filters.setup_name;
    if (filters.session) next.session = filters.session;
    if (filters.market) next.market = filters.market;
    if (filters.tag) next.tag = filters.tag;
    if (filters.start_date) next.start_date = filters.start_date;
    if (filters.end_date) next.end_date = filters.end_date;
    if (filters.profitable) next.profitable = filters.profitable === 'true';
    if (filters.rule_violation) next.rule_violation = filters.rule_violation === 'true';
    if (filters.min_net_pnl) next.min_net_pnl = filters.min_net_pnl;
    if (filters.max_net_pnl) next.max_net_pnl = filters.max_net_pnl;
    return next;
  }, [selectedAccountId, page, pageSize, filters]);

  const trades = useTrades(params, Boolean(selectedAccountId));
  const [exporting, setExporting] = useState(false);

  // If filters shrink the result set below the current page, move to the last page.
  useEffect(() => {
    if (trades.data && trades.data.pages >= 1 && page > trades.data.pages) {
      const next = new URLSearchParams(searchParams);
      next.set('page', String(trades.data.pages));
      setSearchParams(next, { replace: true });
    }
  }, [trades.data, page, searchParams, setSearchParams]);

  const hasActiveFilters = FILTER_KEYS.some((key) => filters[key] !== '');
  const dateRangeInvalid = Boolean(
    filters.start_date && filters.end_date && filters.start_date > filters.end_date,
  );

  function applyFilters() {
    const next = new URLSearchParams();
    for (const key of FILTER_KEYS) {
      const value = draft[key].trim();
      if (value) next.set(key, value);
    }
    if (pageSize !== 20) next.set('page_size', String(pageSize));
    setSearchParams(next);
  }

  function clearFilters() {
    const next = new URLSearchParams();
    if (pageSize !== 20) next.set('page_size', String(pageSize));
    setSearchParams(next);
  }

  function changePage(nextPage: number) {
    const next = new URLSearchParams(searchParams);
    next.set('page', String(nextPage));
    setSearchParams(next);
  }

  function changePageSize(nextSize: number) {
    const next = new URLSearchParams(searchParams);
    if (nextSize === 20) next.delete('page_size');
    else next.set('page_size', String(nextSize));
    next.delete('page');
    setSearchParams(next);
  }

  async function handleExport() {
    if (!selectedAccountId) return;
    setExporting(true);
    try {
      const blob = await csvService.exportTrades({
        accountId: selectedAccountId,
        startDate: filters.start_date || undefined,
        endDate: filters.end_date || undefined,
      });
      downloadBlob(blob, 'trades.csv');
      toast.success('Export downloaded: trades.csv');
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setExporting(false);
    }
  }

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;
  if (!selectedAccountId) {
    return (
      <>
        <PageHeader title="Trades" />
        <AccountRequired message="Select or create an account to see its trades." />
      </>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Trades"
        description={`Trades for ${selectedAccount?.name ?? 'the selected account'}. Filters and pagination are applied by the server.`}
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => void handleExport()}
              loading={exporting}
              disabled={exporting}
            >
              {!exporting ? <Download className="h-4 w-4" aria-hidden="true" /> : null}
              Export CSV
            </Button>
            <Button asChild>
              <Link to="/trades/new">
                <Plus className="h-4 w-4" aria-hidden="true" />
                New trade
              </Link>
            </Button>
          </>
        }
      />

      <Card>
        <CardContent className="pt-4">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              applyFilters();
            }}
          >
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
              <FormField label="Symbol" htmlFor="filter-symbol">
                <Input
                  id="filter-symbol"
                  placeholder="e.g. EURUSD"
                  value={draft.symbol}
                  onChange={(event) => setDraft({ ...draft, symbol: event.target.value })}
                />
              </FormField>
              <FormField label="Direction" htmlFor="filter-direction">
                <Select
                  id="filter-direction"
                  value={draft.direction}
                  onChange={(event) => setDraft({ ...draft, direction: event.target.value })}
                >
                  <option value="">Any</option>
                  {TRADE_DIRECTIONS.map((direction) => (
                    <option key={direction} value={direction}>
                      {direction}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField label="Status" htmlFor="filter-status">
                <Select
                  id="filter-status"
                  value={draft.status}
                  onChange={(event) => setDraft({ ...draft, status: event.target.value })}
                >
                  <option value="">Any</option>
                  {TRADE_STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {status.charAt(0).toUpperCase() + status.slice(1)}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField label="Setup" htmlFor="filter-setup">
                <Input
                  id="filter-setup"
                  placeholder="Setup name"
                  value={draft.setup_name}
                  onChange={(event) => setDraft({ ...draft, setup_name: event.target.value })}
                />
              </FormField>
              <FormField label="Strategy" htmlFor="filter-strategy">
                <Input
                  id="filter-strategy"
                  placeholder="Strategy name"
                  value={draft.strategy_name}
                  onChange={(event) => setDraft({ ...draft, strategy_name: event.target.value })}
                />
              </FormField>
              <FormField label="Session" htmlFor="filter-session">
                <Input
                  id="filter-session"
                  placeholder="e.g. London"
                  value={draft.session}
                  onChange={(event) => setDraft({ ...draft, session: event.target.value })}
                />
              </FormField>
              <FormField label="Market" htmlFor="filter-market">
                <Input
                  id="filter-market"
                  placeholder="e.g. forex"
                  value={draft.market}
                  onChange={(event) => setDraft({ ...draft, market: event.target.value })}
                />
              </FormField>
              <FormField label="Tag" htmlFor="filter-tag">
                <Select
                  id="filter-tag"
                  value={draft.tag}
                  onChange={(event) => setDraft({ ...draft, tag: event.target.value })}
                >
                  <option value="">Any</option>
                  {(tags.data ?? []).map((tag) => (
                    <option key={tag.tag_id} value={tag.name}>
                      {tag.name}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField label="Result" htmlFor="filter-profitable">
                <Select
                  id="filter-profitable"
                  value={draft.profitable}
                  onChange={(event) => setDraft({ ...draft, profitable: event.target.value })}
                >
                  <option value="">Any</option>
                  <option value="true">Profitable</option>
                  <option value="false">Not profitable</option>
                </Select>
              </FormField>
              <FormField label="Rule violation" htmlFor="filter-rule-violation">
                <Select
                  id="filter-rule-violation"
                  value={draft.rule_violation}
                  onChange={(event) => setDraft({ ...draft, rule_violation: event.target.value })}
                >
                  <option value="">Any</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </Select>
              </FormField>
              <FormField label="From date" htmlFor="filter-start">
                <Input
                  id="filter-start"
                  type="date"
                  value={draft.start_date}
                  onChange={(event) => setDraft({ ...draft, start_date: event.target.value })}
                />
              </FormField>
              <FormField label="To date" htmlFor="filter-end">
                <Input
                  id="filter-end"
                  type="date"
                  value={draft.end_date}
                  onChange={(event) => setDraft({ ...draft, end_date: event.target.value })}
                />
              </FormField>
              <FormField label="Min net P&L" htmlFor="filter-min-pnl">
                <Input
                  id="filter-min-pnl"
                  inputMode="decimal"
                  placeholder="e.g. -100"
                  value={draft.min_net_pnl}
                  onChange={(event) => setDraft({ ...draft, min_net_pnl: event.target.value })}
                />
              </FormField>
              <FormField label="Max net P&L" htmlFor="filter-max-pnl">
                <Input
                  id="filter-max-pnl"
                  inputMode="decimal"
                  placeholder="e.g. 500"
                  value={draft.max_net_pnl}
                  onChange={(event) => setDraft({ ...draft, max_net_pnl: event.target.value })}
                />
              </FormField>
            </div>
            {dateRangeInvalid ? (
              <p className="mt-2 text-xs text-loss" role="alert">
                The end date must be on or after the start date.
              </p>
            ) : null}
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <Button type="submit" size="sm">
                Apply filters
              </Button>
              {hasActiveFilters ? (
                <Button type="button" variant="secondary" size="sm" onClick={clearFilters}>
                  <FilterX className="h-3.5 w-3.5" aria-hidden="true" />
                  Clear filters
                </Button>
              ) : null}
              <span className="ml-auto text-xs text-muted-fg" aria-live="polite">
                {trades.data ? `${trades.data.total.toLocaleString('en-US')} trades found` : ''}
              </span>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        {trades.isError ? (
          <ErrorState error={trades.error} onRetry={() => void trades.refetch()} />
        ) : trades.isLoading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 6 }, (_, index) => (
              <Skeleton key={index} className="h-9 w-full" />
            ))}
          </div>
        ) : !trades.data || trades.data.items.length === 0 ? (
          hasActiveFilters ? (
            <EmptyState
              title="No trades match these filters"
              description="Change or clear the filters to see more trades."
              action={
                <Button variant="secondary" size="sm" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <EmptyState
              title="No trades yet"
              description="Add a trade by hand or import a CSV file to get started."
              action={
                <div className="flex flex-wrap justify-center gap-2">
                  <Button asChild size="sm">
                    <Link to="/trades/new">
                      <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      New trade
                    </Link>
                  </Button>
                  <Button asChild variant="secondary" size="sm">
                    <Link to="/data">Import CSV</Link>
                  </Button>
                </div>
              }
            />
          )
        ) : (
          <>
            <TableWrap>
              <Table>
                <THead>
                  <TR>
                    <TH>Entry time</TH>
                    <TH>Symbol</TH>
                    <TH>Dir</TH>
                    <TH>Status</TH>
                    <TH>Entry</TH>
                    <TH>Exit</TH>
                    <TH>Size</TH>
                    <TH>Net P&amp;L</TH>
                    <TH>R</TH>
                    <TH>Setup / Strategy</TH>
                    <TH>
                      <span className="sr-only">Journal</span>
                    </TH>
                  </TR>
                </THead>
                <TBody>
                  {trades.data.items.map((trade) => (
                    <TR key={trade.trade_id} className="hover:bg-hover/60">
                      <TD>
                        <Link
                          to={`/trades/${trade.trade_id}`}
                          className="font-medium text-primary hover:underline"
                        >
                          {formatDateTime(trade.entry_time)}
                        </Link>
                      </TD>
                      <TD>
                        <Link
                          to={`/trades/${trade.trade_id}`}
                          className="font-medium text-fg hover:text-primary hover:underline"
                        >
                          {trade.symbol}
                        </Link>
                      </TD>
                      <TD>
                        <DirectionBadge direction={trade.direction} />
                      </TD>
                      <TD>
                        <TradeStatusBadge status={trade.status} />
                      </TD>
                      <TD className="tabular-nums">{formatNumber(trade.entry_price, { decimals: 5 })}</TD>
                      <TD className="tabular-nums">{formatNumber(trade.exit_price, { decimals: 5 })}</TD>
                      <TD className="tabular-nums">{trade.position_size ?? '—'}</TD>
                      <TD className={`font-medium tabular-nums ${pnlTone(trade.net_pnl)}`}>
                        {formatMoney(trade.net_pnl, currency, { signed: true })}
                      </TD>
                      <TD className={`tabular-nums ${pnlTone(trade.realized_r_multiple)}`}>
                        {formatNumber(trade.realized_r_multiple, { suffix: 'R' })}
                      </TD>
                      <TD>
                        <div className="max-w-44 truncate">{trade.setup_name ?? '—'}</div>
                        {trade.strategy_name ? (
                          <div className="max-w-44 truncate text-[11px] text-muted-fg">
                            {trade.strategy_name}
                          </div>
                        ) : null}
                      </TD>
                      <TD>
                        {trade.has_journal_entry ? (
                          <NotebookPen className="h-3.5 w-3.5 text-primary" aria-label="Has journal entry" />
                        ) : null}
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </TableWrap>
            <div className="flex flex-col items-center justify-between gap-3 border-t border-line px-4 py-3 sm:flex-row">
              <Pagination
                page={trades.data.page}
                pages={trades.data.pages}
                pageSize={trades.data.page_size}
                total={trades.data.total}
                onPageChange={changePage}
                itemLabel="trades"
              />
              <div className="flex items-center gap-2 sm:ml-auto">
                <label htmlFor="trades-page-size" className="text-xs text-muted-fg">
                  Rows per page
                </label>
                <Select
                  id="trades-page-size"
                  value={pageSize}
                  onChange={(event) => changePageSize(Number(event.target.value))}
                  className="w-20"
                >
                  {[10, 20, 50, 100].map((size) => (
                    <option key={size} value={size}>
                      {size}
                    </option>
                  ))}
                </Select>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
