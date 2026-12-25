import { useState } from 'react';
import { ClipboardList, Pencil, Plus, Trash2 } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { ConfirmDialog } from '@/components/ui/confirm-dialog';
import { Skeleton } from '@/components/ui/skeleton';
import { PlanFormDialog } from '@/features/plans/PlanFormDialog';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useDeletePlan, usePlans } from '@/hooks/usePlans';
import { formatMoney, formatNumber } from '@/lib/money';
import type { TradingPlanRead } from '@/types/api';

const RULE_FIELDS: Array<{ key: keyof TradingPlanRead; label: string }> = [
  { key: 'setup_criteria', label: 'Setup criteria' },
  { key: 'entry_rules', label: 'Entry rules' },
  { key: 'exit_rules', label: 'Exit rules' },
  { key: 'stop_loss_rules', label: 'Stop loss rules' },
  { key: 'position_sizing_rules', label: 'Position sizing rules' },
];

export function PlansPage() {
  const plans = usePlans(false);
  const deletePlan = useDeletePlan();
  const { selectedAccount } = useAccountContext();
  const currency = selectedAccount?.currency ?? null;
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<TradingPlanRead | null>(null);
  const [pendingDelete, setPendingDelete] = useState<TradingPlanRead | null>(null);

  function openCreate() {
    setEditing(null);
    setFormOpen(true);
  }

  function openEdit(plan: TradingPlanRead) {
    setEditing(plan);
    setFormOpen(true);
  }

  async function handleDelete() {
    if (!pendingDelete) return;
    try {
      await deletePlan.mutateAsync(pendingDelete.plan_id);
      setPendingDelete(null);
    } catch {
      // The mutation hook shows the error toast (for example when trades use this plan).
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Trading Plans"
        description="Your written rules: markets, sessions, setups, entries, exits and limits. Trades and the risk check can reference a plan."
        actions={
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            New plan
          </Button>
        }
      />

      {plans.isError ? (
        <Card>
          <ErrorState error={plans.error} onRetry={() => void plans.refetch()} />
        </Card>
      ) : plans.isLoading ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {Array.from({ length: 2 }, (_, index) => (
            <Skeleton key={index} className="h-64 w-full" />
          ))}
        </div>
      ) : (plans.data ?? []).length === 0 ? (
        <Card>
          <EmptyState
            icon={<ClipboardList className="h-5 w-5" aria-hidden="true" />}
            title="No trading plans yet"
            description="Write a plan so every trade and risk check can be measured against your rules."
            action={
              <Button onClick={openCreate}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Create your first plan
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          {(plans.data ?? []).map((plan) => (
            <Card key={plan.plan_id} className="flex flex-col">
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="truncate text-base font-semibold text-fg">{plan.name}</h2>
                    <Badge variant={plan.is_active ? 'success' : 'neutral'}>
                      {plan.is_active ? 'Active' : 'Inactive'}
                    </Badge>
                  </div>
                  {plan.description ? (
                    <p className="mt-1 text-xs whitespace-pre-wrap text-muted-fg">{plan.description}</p>
                  ) : null}
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button
                    variant="ghost"
                    size="iconSm"
                    onClick={() => openEdit(plan)}
                    aria-label={`Edit ${plan.name}`}
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="iconSm"
                    onClick={() => setPendingDelete(plan)}
                    aria-label={`Delete ${plan.name}`}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-loss" aria-hidden="true" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="flex flex-1 flex-col gap-4">
                <div className="flex flex-wrap gap-1">
                  {plan.markets.map((market) => (
                    <Badge key={market} variant="primary">
                      {market}
                    </Badge>
                  ))}
                  {plan.allowed_sessions.map((session) => (
                    <Badge key={session} variant="outline">
                      {session}
                    </Badge>
                  ))}
                </div>

                <dl className="grid grid-cols-3 gap-3 border-y border-line py-3 text-xs">
                  <div>
                    <dt className="text-muted-fg">Risk per trade limit</dt>
                    <dd className="mt-0.5 font-medium text-fg tabular-nums">
                      {formatNumber(plan.risk_per_trade_limit)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-fg">Daily loss limit</dt>
                    <dd className="mt-0.5 font-medium text-fg tabular-nums">
                      {formatMoney(plan.daily_loss_limit, currency)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-fg">Max open positions</dt>
                    <dd className="mt-0.5 font-medium text-fg tabular-nums">
                      {plan.max_simultaneous_positions ?? '—'}
                    </dd>
                  </div>
                </dl>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {RULE_FIELDS.map(({ key, label }) => {
                    const value = plan[key];
                    if (typeof value !== 'string' || !value.trim()) return null;
                    return (
                      <div key={key}>
                        <h3 className="text-[11px] font-medium tracking-wide text-muted-fg uppercase">
                          {label}
                        </h3>
                        <p className="mt-0.5 text-xs whitespace-pre-wrap text-fg">{value}</p>
                      </div>
                    );
                  })}
                </div>

                <div className="mt-auto flex flex-wrap gap-2 pt-1">
                  <Button variant="secondary" size="sm" onClick={() => openEdit(plan)}>
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                    Edit plan
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <PlanFormDialog
        open={formOpen}
        onOpenChange={(next) => {
          setFormOpen(next);
          if (!next) setEditing(null);
        }}
        plan={editing}
      />

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        onOpenChange={(next) => {
          if (!next && !deletePlan.isPending) setPendingDelete(null);
        }}
        title="Delete trading plan?"
        description={pendingDelete ? `Plan: ${pendingDelete.name}` : ''}
        confirmLabel="Delete plan"
        destructive
        loading={deletePlan.isPending}
        onConfirm={() => void handleDelete()}
        body={
          <p className="text-sm text-muted-fg">
            This removes the plan. If trades still reference it, the server rejects the delete and shows the
            reason.
          </p>
        }
      />
    </div>
  );
}
