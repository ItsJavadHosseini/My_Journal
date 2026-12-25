import { useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { CheckCircle2, ShieldCheck, XCircle } from 'lucide-react';
import { AccountRequired } from '@/components/common/AccountRequired';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { FormField } from '@/components/ui/form-field';
import { Input, Select } from '@/components/ui/input';
import { Switch } from '@/components/ui/switch';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { usePlans } from '@/hooks/usePlans';
import { useRiskCheck } from '@/hooks/useRiskCheck';
import { localInputToIso, nowLocalInput } from '@/lib/dates';
import { applyServerErrors, getErrorMessage, isApiError } from '@/lib/errors';
import { decimalOrNull, optionalDateTime, optionalDecimal, requiredDecimal, textOrNull } from '@/lib/forms';
import { formatMoney, formatNumber, formatPercent, pnlTone } from '@/lib/money';
import type { RiskCheckRequest, RiskCheckResponse, RiskIssue } from '@/types/api';

const riskSchema = z.object({
  symbol: z.string().trim().min(1, 'Symbol is required'),
  direction: z.enum(['BUY', 'SELL']),
  position_size: requiredDecimal('Position size', { positive: true }),
  entry_price: requiredDecimal('Entry price', { positive: true }),
  stop_loss: optionalDecimal('Stop loss', { positive: true }),
  take_profit: optionalDecimal('Take profit', { positive: true }),
  entry_time: optionalDateTime('Entry time'),
  contract_size: optionalDecimal('Contract size', { positive: true }),
  quote_to_account_currency_rate: optionalDecimal('Conversion rate', { positive: true }),
  risk_amount: optionalDecimal('Risk amount', { positive: true }),
  plan_id: z.string().trim(),
  same_quote_currency: z.boolean(),
});

type RiskFormValues = z.infer<typeof riskSchema>;

const FIELD_NAMES = [
  'symbol',
  'direction',
  'position_size',
  'entry_price',
  'stop_loss',
  'take_profit',
  'entry_time',
  'contract_size',
  'quote_to_account_currency_rate',
  'risk_amount',
  'plan_id',
  'same_quote_currency',
];

function defaults(): RiskFormValues {
  return {
    symbol: '',
    direction: 'BUY',
    position_size: '',
    entry_price: '',
    stop_loss: '',
    take_profit: '',
    entry_time: nowLocalInput(),
    contract_size: '',
    quote_to_account_currency_rate: '',
    risk_amount: '',
    plan_id: '',
    same_quote_currency: false,
  };
}

function IssueList({ issues, tone }: { issues: RiskIssue[]; tone: 'danger' | 'warning' }) {
  if (issues.length === 0) return null;
  const border = tone === 'danger' ? 'border-loss/30 bg-loss-soft' : 'border-warning/30 bg-warning-soft';
  const text = tone === 'danger' ? 'text-loss' : 'text-warning';
  return (
    <ul className="space-y-2">
      {issues.map((issue, index) => (
        <li key={`${issue.code}-${index}`} className={`rounded-lg border px-3 py-2 text-xs ${border}`}>
          <div className="flex flex-wrap items-center gap-2">
            <span className={`font-semibold ${text}`}>{issue.message}</span>
            <Badge variant="outline" className="font-mono">
              {issue.code}
            </Badge>
          </div>
          {issue.limit !== null || issue.actual !== null ? (
            <p className="mt-1 text-muted-fg">
              {issue.actual !== null ? `Actual: ${issue.actual}` : ''}
              {issue.actual !== null && issue.limit !== null ? ' · ' : ''}
              {issue.limit !== null ? `Limit: ${issue.limit}` : ''}
            </p>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function ResultPanel({ result, currency }: { result: RiskCheckResponse; currency: string | null }) {
  return (
    <div className="space-y-4">
      <div
        role="status"
        className={
          result.passed
            ? 'flex items-start gap-2 rounded-lg border border-profit/30 bg-profit-soft px-3 py-2.5'
            : 'flex items-start gap-2 rounded-lg border border-loss/30 bg-loss-soft px-3 py-2.5'
        }
      >
        {result.passed ? (
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-profit" aria-hidden="true" />
        ) : (
          <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-loss" aria-hidden="true" />
        )}
        <div>
          <p
            className={
              result.passed ? 'text-sm font-semibold text-profit' : 'text-sm font-semibold text-loss'
            }
          >
            {result.passed ? 'Risk check passed' : 'Risk check failed'}
          </p>
          <p className="mt-0.5 text-xs text-muted-fg">
            {result.passed
              ? 'No limit violations were found for this trade.'
              : `${result.violations.length} violation${result.violations.length === 1 ? '' : 's'} found. Review them before taking the trade.`}
          </p>
        </div>
      </div>

      {result.violations.length > 0 ? (
        <div>
          <h3 className="mb-2 text-xs font-semibold text-fg">Violations</h3>
          <IssueList issues={result.violations} tone="danger" />
        </div>
      ) : null}

      {result.warnings.length > 0 ? (
        <div>
          <h3 className="mb-2 text-xs font-semibold text-fg">Warnings</h3>
          <IssueList issues={result.warnings} tone="warning" />
        </div>
      ) : null}

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-xs">
        <div>
          <dt className="text-muted-fg">Risk amount</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatMoney(result.risk_amount, currency)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Risk %</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">{formatPercent(result.risk_percentage)}</dd>
        </div>
        <div>
          <dt className="text-muted-fg">Reward / risk ratio</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatNumber(result.reward_risk_ratio)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Reference balance</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatMoney(result.reference_balance, currency)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Account status</dt>
          <dd className="mt-0.5 font-medium text-fg capitalize">{result.account_status}</dd>
        </div>
        <div>
          <dt className="text-muted-fg">Open positions</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">{result.open_positions}</dd>
        </div>
        <div>
          <dt className="text-muted-fg">Aggregate open risk</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatMoney(result.aggregate_open_risk, currency)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Daily loss limit</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatMoney(result.daily_loss_limit, currency)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Daily realized loss</dt>
          <dd className={`mt-0.5 font-medium tabular-nums ${pnlTone(result.daily_realized_loss)}`}>
            {formatMoney(result.daily_realized_loss, currency)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Current drawdown</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatMoney(result.current_drawdown, currency)}
            {result.current_drawdown_percentage != null
              ? ` (${formatPercent(result.current_drawdown_percentage)})`
              : ''}
          </dd>
        </div>
        <div>
          <dt className="text-muted-fg">Maximum drawdown limit</dt>
          <dd className="mt-0.5 font-medium text-fg tabular-nums">
            {formatMoney(result.maximum_drawdown_limit, currency)}
          </dd>
        </div>
      </dl>
    </div>
  );
}

export function RiskCheckPage() {
  const { selectedAccountId, selectedAccount, isLoading: accountsLoading } = useAccountContext();
  const plans = usePlans(true);
  const riskCheck = useRiskCheck();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors },
  } = useForm<RiskFormValues>({ resolver: zodResolver(riskSchema), defaultValues: defaults() });

  async function onSubmit(values: RiskFormValues) {
    if (!selectedAccountId) return;
    setFormError(null);
    const payload: RiskCheckRequest = {
      account_id: selectedAccountId,
      symbol: values.symbol.trim(),
      direction: values.direction,
      position_size: values.position_size.trim(),
      entry_price: values.entry_price.trim(),
      stop_loss: decimalOrNull(values.stop_loss),
      take_profit: decimalOrNull(values.take_profit),
      plan_id: textOrNull(values.plan_id),
      entry_time: localInputToIso(values.entry_time),
      contract_size: decimalOrNull(values.contract_size),
      quote_to_account_currency_rate: decimalOrNull(values.quote_to_account_currency_rate),
      same_quote_currency: values.same_quote_currency,
      risk_amount: decimalOrNull(values.risk_amount),
    };
    try {
      await riskCheck.mutateAsync(payload);
    } catch (error) {
      if (isApiError(error)) {
        applyServerErrors(
          error.fieldErrors,
          FIELD_NAMES,
          setError as unknown as Parameters<typeof applyServerErrors>[2],
        );
      }
      setFormError(getErrorMessage(error));
    }
  }

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;
  if (!selectedAccountId) {
    return (
      <>
        <PageHeader title="Risk Check" />
        <AccountRequired message="Select or create an account before running a risk check." />
      </>
    );
  }

  const currency = selectedAccount?.currency ?? null;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Risk Check"
        description={`Check a planned trade against the limits of ${selectedAccount?.name ?? 'the selected account'} before you enter it. The server calculates risk and compares it with the account rules.`}
      />

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader>
            <CardTitle>Planned trade</CardTitle>
            <CardDescription>
              Entry, stop loss and take profit are evaluated by the backend risk engine.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
              {formError ? (
                <div
                  role="alert"
                  className="rounded-lg border border-loss/30 bg-loss-soft px-3 py-2 text-sm text-loss"
                >
                  {formError}
                </div>
              ) : null}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <FormField label="Symbol" htmlFor="risk-symbol" required error={errors.symbol?.message}>
                  <Input
                    id="risk-symbol"
                    placeholder="e.g. EURUSD"
                    {...register('symbol')}
                    aria-invalid={Boolean(errors.symbol)}
                  />
                </FormField>
                <FormField
                  label="Direction"
                  htmlFor="risk-direction"
                  required
                  error={errors.direction?.message}
                >
                  <Select id="risk-direction" {...register('direction')}>
                    <option value="BUY">BUY</option>
                    <option value="SELL">SELL</option>
                  </Select>
                </FormField>
                <FormField
                  label="Position size"
                  htmlFor="risk-size"
                  required
                  error={errors.position_size?.message}
                >
                  <Input
                    id="risk-size"
                    inputMode="decimal"
                    {...register('position_size')}
                    aria-invalid={Boolean(errors.position_size)}
                  />
                </FormField>
                <FormField
                  label="Entry price"
                  htmlFor="risk-entry"
                  required
                  error={errors.entry_price?.message}
                >
                  <Input
                    id="risk-entry"
                    inputMode="decimal"
                    {...register('entry_price')}
                    aria-invalid={Boolean(errors.entry_price)}
                  />
                </FormField>
                <FormField label="Stop loss" htmlFor="risk-stop" error={errors.stop_loss?.message}>
                  <Input id="risk-stop" inputMode="decimal" {...register('stop_loss')} />
                </FormField>
                <FormField label="Take profit" htmlFor="risk-take-profit" error={errors.take_profit?.message}>
                  <Input id="risk-take-profit" inputMode="decimal" {...register('take_profit')} />
                </FormField>
                <FormField
                  label="Trading plan"
                  htmlFor="risk-plan"
                  error={errors.plan_id?.message}
                  hint="Only active plans are listed."
                >
                  <Select id="risk-plan" {...register('plan_id')}>
                    <option value="">No plan</option>
                    {(plans.data ?? []).map((plan) => (
                      <option key={plan.plan_id} value={plan.plan_id}>
                        {plan.name}
                      </option>
                    ))}
                  </Select>
                </FormField>
                <FormField
                  label="Entry time"
                  htmlFor="risk-entry-time"
                  error={errors.entry_time?.message}
                  hint="Defaults to now. Used for daily loss checks."
                >
                  <Input id="risk-entry-time" type="datetime-local" {...register('entry_time')} />
                </FormField>
                <FormField
                  label="Contract size"
                  htmlFor="risk-contract-size"
                  error={errors.contract_size?.message}
                >
                  <Input id="risk-contract-size" inputMode="decimal" {...register('contract_size')} />
                </FormField>
                <FormField
                  label="Quote to account currency rate"
                  htmlFor="risk-conversion"
                  error={errors.quote_to_account_currency_rate?.message}
                  hint="Needed when the quote currency differs from the account currency."
                >
                  <Input
                    id="risk-conversion"
                    inputMode="decimal"
                    {...register('quote_to_account_currency_rate')}
                  />
                </FormField>
                <FormField
                  label="Risk amount"
                  htmlFor="risk-amount"
                  error={errors.risk_amount?.message}
                  hint="Optional explicit risk in account currency."
                >
                  <Input id="risk-amount" inputMode="decimal" {...register('risk_amount')} />
                </FormField>
                <div className="flex items-center gap-2 pt-5">
                  <Switch
                    id="risk-same-quote"
                    checked={watch('same_quote_currency')}
                    onCheckedChange={(checked) =>
                      setValue('same_quote_currency', checked, { shouldDirty: true })
                    }
                    aria-label="Quote currency equals account currency"
                  />
                  <label htmlFor="risk-same-quote" className="text-xs text-fg">
                    Quote currency equals account currency
                  </label>
                </div>
              </div>
              <div className="flex justify-end">
                <Button type="submit" loading={riskCheck.isPending}>
                  {!riskCheck.isPending ? <ShieldCheck className="h-4 w-4" aria-hidden="true" /> : null}
                  Run risk check
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Result</CardTitle>
            <CardDescription>The latest check result from the backend risk engine.</CardDescription>
          </CardHeader>
          <CardContent>
            {riskCheck.isError && !formError ? (
              <ErrorState compact error={riskCheck.error} />
            ) : riskCheck.data ? (
              <ResultPanel result={riskCheck.data} currency={currency} />
            ) : (
              <EmptyState
                icon={<ShieldCheck className="h-5 w-5" aria-hidden="true" />}
                title="No check yet"
                description="Fill in the planned trade and run the check. Violations, warnings and calculated risk appear here."
              />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
