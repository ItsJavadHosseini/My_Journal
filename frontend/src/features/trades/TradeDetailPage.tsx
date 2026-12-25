import { useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, NotebookPen, Pencil, Play, Trash2, XCircle } from 'lucide-react';
import { ConfirmDialog } from '@/components/ui/confirm-dialog';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog } from '@/components/ui/dialog';
import { FormField } from '@/components/ui/form-field';
import { Textarea } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { ErrorState } from '@/components/common/ErrorState';
import { PageLoader } from '@/components/common/PageLoader';
import { DirectionBadge, TradeStatusBadge } from '@/components/common/StatusBadge';
import { CloseTradeDialog } from '@/features/trades/CloseTradeDialog';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useJournalEntries } from '@/hooks/useJournal';
import { usePlans } from '@/hooks/usePlans';
import { useCancelTrade, useDeleteTrade, useTrade, useUpdateTrade } from '@/hooks/useTrades';
import { formatDateTime } from '@/lib/dates';
import { textOrNull } from '@/lib/forms';
import { formatMoney, formatNumber, formatPercent, pnlTone } from '@/lib/money';

function DetailItem({
  label,
  children,
  wide = false,
}: {
  label: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <div className={wide ? 'sm:col-span-2 xl:col-span-3' : 'min-w-0'}>
      <dt className="text-[11px] font-medium tracking-wide text-muted-fg uppercase">{label}</dt>
      <dd className="mt-0.5 text-sm break-words text-fg">{children}</dd>
    </div>
  );
}

export function TradeDetailPage() {
  const { tradeId } = useParams<{ tradeId: string }>();
  const navigate = useNavigate();
  const { accounts } = useAccountContext();
  const tradeQuery = useTrade(tradeId);
  const plans = usePlans(false);
  const journal = useJournalEntries(tradeId);
  const updateTrade = useUpdateTrade(tradeId ?? '');
  const cancelTrade = useCancelTrade(tradeId ?? '');
  const deleteTrade = useDeleteTrade();

  const [closeOpen, setCloseOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [deleteOpen, setDeleteOpen] = useState(false);

  if (tradeQuery.isLoading) return <PageLoader />;

  if (tradeQuery.isError || !tradeQuery.data) {
    return (
      <>
        <Link
          to="/trades"
          className="mb-2 inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to trades
        </Link>
        <Card>
          <ErrorState error={tradeQuery.error} onRetry={() => void tradeQuery.refetch()} />
        </Card>
      </>
    );
  }

  const trade = tradeQuery.data;
  const account = accounts.find((item) => item.account_id === trade.account_id);
  const currency = account?.currency ?? null;
  const plan = plans.data?.find((item) => item.plan_id === trade.plan_id);
  const journalEntry = journal.data?.find((entry) => entry.trade_id === trade.trade_id);
  const tradeTags = trade.tags ?? [];
  const isPlanned = trade.status === 'planned';
  const isOpen = trade.status === 'open';

  async function handleMarkOpen() {
    try {
      await updateTrade.mutateAsync({ status: 'open' });
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  async function handleCancel() {
    try {
      await cancelTrade.mutateAsync(textOrNull(cancelReason) ?? undefined);
      setCancelOpen(false);
      setCancelReason('');
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  async function handleDelete() {
    try {
      await deleteTrade.mutateAsync({
        tradeId: trade.trade_id,
        force: trade.status !== 'planned',
      });
      setDeleteOpen(false);
      navigate('/trades');
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  return (
    <div className="space-y-4">
      <Link
        to="/trades"
        className="inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to trades
      </Link>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight text-fg">{trade.symbol}</h1>
            <DirectionBadge direction={trade.direction} />
            <TradeStatusBadge status={trade.status} />
          </div>
          <p className="mt-1 text-sm text-muted-fg">
            {account?.name ?? trade.account_id} · Entry {formatDateTime(trade.entry_time)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isPlanned ? (
            <Button onClick={() => void handleMarkOpen()} loading={updateTrade.isPending}>
              {!updateTrade.isPending ? <Play className="h-4 w-4" aria-hidden="true" /> : null}
              Mark as open
            </Button>
          ) : null}
          {isOpen ? <Button onClick={() => setCloseOpen(true)}>Close trade</Button> : null}
          <Button asChild variant="secondary">
            <Link to={`/trades/${trade.trade_id}/edit`}>
              <Pencil className="h-4 w-4" aria-hidden="true" />
              Edit
            </Link>
          </Button>
          {isPlanned || isOpen ? (
            <Button variant="secondary" onClick={() => setCancelOpen(true)}>
              <XCircle className="h-4 w-4" aria-hidden="true" />
              Cancel trade
            </Button>
          ) : null}
          <Button variant="dangerOutline" onClick={() => setDeleteOpen(true)}>
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            Delete
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Trade details</CardTitle>
              <CardDescription>
                All values are stored for this trade and validated by the server.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid grid-cols-1 gap-x-4 gap-y-3 sm:grid-cols-2 xl:grid-cols-3">
                <DetailItem label="Account">{account?.name ?? trade.account_id}</DetailItem>
                <DetailItem label="Symbol">{trade.symbol}</DetailItem>
                <DetailItem label="Direction">{trade.direction}</DetailItem>
                <DetailItem label="Status">{trade.status}</DetailItem>
                <DetailItem label="Market">{trade.market ?? '—'}</DetailItem>
                <DetailItem label="Timeframe">{trade.timeframe ?? '—'}</DetailItem>
                <DetailItem label="Session">{trade.session ?? '—'}</DetailItem>
                <DetailItem label="Setup">{trade.setup_name ?? '—'}</DetailItem>
                <DetailItem label="Strategy">{trade.strategy_name ?? '—'}</DetailItem>
                <DetailItem label="Trading plan">
                  {trade.plan_id ? (plan?.name ?? trade.plan_id) : '—'}
                </DetailItem>
                <DetailItem label="Position size">{trade.position_size ?? '—'}</DetailItem>
                <DetailItem label="Contract size">{trade.contract_size ?? '—'}</DetailItem>
                <DetailItem label="Position ID">{trade.position_id ?? '—'}</DetailItem>
                <DetailItem label="Entry time">{formatDateTime(trade.entry_time)}</DetailItem>
                <DetailItem label="Entry price">
                  {formatNumber(trade.entry_price, { decimals: 5 })}
                </DetailItem>
                <DetailItem label="Stop loss">{formatNumber(trade.stop_loss, { decimals: 5 })}</DetailItem>
                <DetailItem label="Take profit">
                  {formatNumber(trade.take_profit, { decimals: 5 })}
                </DetailItem>
                <DetailItem label="Exit time">{formatDateTime(trade.exit_time)}</DetailItem>
                <DetailItem label="Exit price">{formatNumber(trade.exit_price, { decimals: 5 })}</DetailItem>
                <DetailItem label="Created">{formatDateTime(trade.created_at)}</DetailItem>
                <DetailItem label="Updated">{formatDateTime(trade.updated_at)}</DetailItem>
                <DetailItem label="Tags" wide>
                  {tradeTags.length === 0 ? (
                    '—'
                  ) : (
                    <span className="flex flex-wrap gap-1">
                      {tradeTags.map((tag) => (
                        <Badge key={tag} variant="outline">
                          {tag}
                        </Badge>
                      ))}
                    </span>
                  )}
                </DetailItem>
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Execution notes</CardTitle>
            </CardHeader>
            <CardContent>
              {trade.execution_notes ? (
                <p className="text-sm whitespace-pre-wrap text-fg">{trade.execution_notes}</p>
              ) : (
                <p className="text-sm text-muted-fg">No execution notes for this trade.</p>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Profit &amp; loss</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <p className="text-[11px] font-medium tracking-wide text-muted-fg uppercase">Net P&amp;L</p>
                <p
                  className={`mt-0.5 text-2xl font-semibold tracking-tight tabular-nums ${pnlTone(trade.net_pnl)}`}
                >
                  {formatMoney(trade.net_pnl, currency, { signed: true })}
                </p>
              </div>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-3 border-t border-line pt-3">
                <DetailItem label="Gross P&L">
                  {formatMoney(trade.gross_pnl, currency, { signed: true })}
                </DetailItem>
                <DetailItem label="Commission">{formatMoney(trade.commission, currency)}</DetailItem>
                <DetailItem label="Swap">{formatMoney(trade.swap, currency)}</DetailItem>
                <DetailItem label="Other fees">{formatMoney(trade.other_fees, currency)}</DetailItem>
                <DetailItem label="Initial risk">
                  {formatMoney(trade.initial_risk_amount, currency)}
                </DetailItem>
                <DetailItem label="Risk %">{formatPercent(trade.risk_percentage)}</DetailItem>
                <DetailItem label="Planned RR">{formatNumber(trade.planned_reward_risk_ratio)}</DetailItem>
                <DetailItem label="Realized R">
                  {formatNumber(trade.realized_r_multiple, { suffix: 'R' })}
                </DetailItem>
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-start justify-between gap-2">
              <div>
                <CardTitle>Journal</CardTitle>
                <CardDescription>One reflection entry can be linked to this trade.</CardDescription>
              </div>
              <NotebookPen className="mt-0.5 h-4 w-4 shrink-0 text-muted-fg" aria-hidden="true" />
            </CardHeader>
            <CardContent>
              {journal.isLoading ? (
                <Skeleton className="h-20 w-full" />
              ) : journal.isError ? (
                <ErrorState compact error={journal.error} onRetry={() => void journal.refetch()} />
              ) : journalEntry ? (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-muted-fg">
                    <Badge variant="primary">
                      Discipline{' '}
                      {journalEntry.discipline_score != null ? `${journalEntry.discipline_score}/5` : '—'}
                    </Badge>
                    <span>Updated {formatDateTime(journalEntry.updated_at)}</span>
                  </div>
                  {journalEntry.lessons_learned ? (
                    <p className="line-clamp-4 text-sm text-fg">{journalEntry.lessons_learned}</p>
                  ) : null}
                  {journalEntry.rule_violations.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {journalEntry.rule_violations.map((violation) => (
                        <Badge key={violation} variant="danger">
                          {violation}
                        </Badge>
                      ))}
                    </div>
                  ) : null}
                  <div className="flex flex-wrap gap-2">
                    <Button asChild variant="secondary" size="sm">
                      <Link to={`/journal/${journalEntry.entry_id}`}>View entry</Link>
                    </Button>
                    <Button asChild variant="secondary" size="sm">
                      <Link to={`/journal/${journalEntry.entry_id}/edit`}>Edit entry</Link>
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-sm text-muted-fg">No journal entry for this trade yet.</p>
                  <Button asChild variant="secondary" size="sm">
                    <Link to={`/journal/new?tradeId=${trade.trade_id}`}>Add journal entry</Link>
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      <CloseTradeDialog trade={trade} open={closeOpen} onOpenChange={setCloseOpen} />

      <Dialog
        open={cancelOpen}
        onOpenChange={(next) => {
          if (!cancelTrade.isPending) setCancelOpen(next);
        }}
        title="Cancel trade"
        description="Planned and open trades can be cancelled. Cancelled trades stay in the journal as a record."
        footer={
          <>
            <Button variant="secondary" onClick={() => setCancelOpen(false)} disabled={cancelTrade.isPending}>
              Keep trade
            </Button>
            <Button variant="danger" onClick={() => void handleCancel()} loading={cancelTrade.isPending}>
              Cancel trade
            </Button>
          </>
        }
      >
        <FormField
          label="Reason (optional)"
          htmlFor="cancel-reason"
          hint="The reason is stored with the cancellation."
        >
          <Textarea
            id="cancel-reason"
            rows={3}
            maxLength={500}
            value={cancelReason}
            onChange={(event) => setCancelReason(event.target.value)}
            placeholder="e.g. Setup invalidated before entry"
          />
        </FormField>
      </Dialog>

      <ConfirmDialog
        open={deleteOpen}
        onOpenChange={(next) => {
          if (!deleteTrade.isPending) setDeleteOpen(next);
        }}
        title="Delete trade?"
        description={`${trade.symbol} · ${trade.direction} · ${formatDateTime(trade.entry_time)}`}
        confirmLabel="Delete trade"
        destructive
        loading={deleteTrade.isPending}
        onConfirm={() => void handleDelete()}
        body={
          <p className="text-sm text-muted-fg">
            This permanently removes the trade and cannot be undone.
            {trade.status !== 'planned'
              ? ` The trade is ${trade.status}, so it is deleted with the server's forced delete option.`
              : ''}
          </p>
        }
      />
    </div>
  );
}
