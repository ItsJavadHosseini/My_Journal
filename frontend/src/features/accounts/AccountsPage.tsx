import { useState } from 'react';
import { Building2, Camera, CheckCircle2, Pencil, Plus } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { AccountStatusBadge } from '@/components/common/StatusBadge';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { AccountFormDialog } from '@/features/accounts/AccountFormDialog';
import { SnapshotDialog } from '@/features/accounts/SnapshotDialog';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useAccounts } from '@/hooks/useAccounts';
import { cn } from '@/lib/cn';
import { formatDate } from '@/lib/dates';
import { formatMoney, pnlTone } from '@/lib/money';
import type { AccountRead } from '@/types/api';

function LimitItem({ label, value }: { label: string; value: string | null }) {
  if (value === null) return null;
  return (
    <div>
      <dt className="text-[11px] text-muted-fg">{label}</dt>
      <dd className="mt-0.5 text-xs font-medium text-fg tabular-nums">{value}</dd>
    </div>
  );
}

export function AccountsPage() {
  const { accounts, selectedAccountId, selectAccount, isLoading } = useAccountContext();
  const { isError, error, refetch } = useAccounts();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<AccountRead | null>(null);
  const [snapshotFor, setSnapshotFor] = useState<AccountRead | null>(null);
  const [snapshotOpen, setSnapshotOpen] = useState(false);

  function openCreate() {
    setEditing(null);
    setFormOpen(true);
  }

  function openEdit(account: AccountRead) {
    setEditing(account);
    setFormOpen(true);
  }

  function openSnapshot(account: AccountRead) {
    setSnapshotFor(account);
    setSnapshotOpen(true);
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Accounts"
        description="Each account keeps its own trades, balances and analytics. The selected account is shared across all pages. Accounts cannot be deleted by the API; set the status to Closed to archive one."
        actions={
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            New account
          </Button>
        }
      />

      {isLoading ? (
        <PageLoader label="Loading accounts…" />
      ) : isError ? (
        <Card>
          <ErrorState error={error} onRetry={() => void refetch()} />
        </Card>
      ) : accounts.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Building2 className="h-5 w-5" aria-hidden="true" />}
            title="No accounts yet"
            description="Create a trading account to start recording trades and tracking performance."
            action={
              <Button onClick={openCreate}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Create your first account
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {accounts.map((account) => {
            const selected = account.account_id === selectedAccountId;
            const currency = account.currency ?? null;
            return (
              <Card
                key={account.account_id}
                className={cn('flex flex-col', selected && 'border-primary/60 ring-1 ring-primary/30')}
              >
                <CardHeader className="flex-row items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="truncate text-base font-semibold text-fg">{account.name}</h2>
                      <Badge variant="outline" className="capitalize">
                        {account.account_type}
                      </Badge>
                      <AccountStatusBadge status={account.status} />
                      {selected ? (
                        <Badge variant="primary" className="gap-1">
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                          Selected
                        </Badge>
                      ) : null}
                    </div>
                    <p className="mt-1 truncate text-xs text-muted-fg">
                      {[account.broker_or_prop_firm, account.platform, account.currency]
                        .filter(Boolean)
                        .join(' · ') || 'No broker details'}
                      {account.evaluation_stage ? ` · ${account.evaluation_stage}` : ''}
                      {account.start_date ? ` · Started ${formatDate(account.start_date)}` : ''}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <Button
                      variant="ghost"
                      size="iconSm"
                      onClick={() => openEdit(account)}
                      aria-label={`Edit ${account.name}`}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="iconSm"
                      onClick={() => openSnapshot(account)}
                      aria-label={`Add balance snapshot for ${account.name}`}
                    >
                      <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col gap-4">
                  <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div>
                      <dt className="text-[11px] text-muted-fg">Balance</dt>
                      <dd className="mt-0.5 text-sm font-semibold text-fg tabular-nums">
                        {formatMoney(account.balance, currency)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] text-muted-fg">Equity</dt>
                      <dd className="mt-0.5 text-sm font-semibold text-fg tabular-nums">
                        {formatMoney(account.equity, currency)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] text-muted-fg">Realized P&amp;L</dt>
                      <dd
                        className={cn(
                          'mt-0.5 text-sm font-semibold tabular-nums',
                          pnlTone(account.realized_pnl),
                        )}
                      >
                        {formatMoney(account.realized_pnl, currency, { signed: true })}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] text-muted-fg">Initial balance</dt>
                      <dd className="mt-0.5 text-sm font-semibold text-fg tabular-nums">
                        {formatMoney(account.initial_balance, currency)}
                      </dd>
                    </div>
                  </dl>

                  <dl className="grid grid-cols-3 gap-3 border-t border-line pt-3">
                    <LimitItem
                      label="Daily DD limit"
                      value={
                        account.daily_drawdown_limit != null
                          ? formatMoney(account.daily_drawdown_limit, currency)
                          : null
                      }
                    />
                    <LimitItem
                      label="Max DD limit"
                      value={
                        account.maximum_drawdown_limit != null
                          ? formatMoney(account.maximum_drawdown_limit, currency)
                          : null
                      }
                    />
                    <LimitItem
                      label="Profit target"
                      value={
                        account.profit_target != null ? formatMoney(account.profit_target, currency) : null
                      }
                    />
                  </dl>

                  <div className="mt-auto flex flex-wrap items-center gap-2 pt-1">
                    {selected ? (
                      <Button variant="secondary" size="sm" disabled>
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Active account
                      </Button>
                    ) : (
                      <Button size="sm" onClick={() => selectAccount(account.account_id)}>
                        Use this account
                      </Button>
                    )}
                    <Button variant="secondary" size="sm" onClick={() => openEdit(account)}>
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                      Edit
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => openSnapshot(account)}>
                      <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                      Snapshot
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <AccountFormDialog
        open={formOpen}
        onOpenChange={(next) => {
          setFormOpen(next);
          if (!next) setEditing(null);
        }}
        account={editing}
        onCreated={(created) => selectAccount(created.account_id)}
      />
      <SnapshotDialog
        account={snapshotFor}
        open={snapshotOpen}
        onOpenChange={(next) => {
          setSnapshotOpen(next);
          if (!next) setSnapshotFor(null);
        }}
      />
    </div>
  );
}
