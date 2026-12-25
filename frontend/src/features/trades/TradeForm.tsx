import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { FormField } from '@/components/ui/form-field';
import { Input, Select, Textarea } from '@/components/ui/input';
import { TradeStatusBadge } from '@/components/common/StatusBadge';
import { usePlans } from '@/hooks/usePlans';
import { useCreateTrade, useUpdateTrade } from '@/hooks/useTrades';
import { isoToLocalInput, localInputToIso, nowLocalInput } from '@/lib/dates';
import { applyServerErrors, getErrorMessage, isApiError } from '@/lib/errors';
import {
  decimalOrNull,
  optionalDateTime,
  optionalDecimal,
  requiredDateTime,
  requiredDecimal,
  splitList,
  textOrNull,
} from '@/lib/forms';
import type { TradeCreate, TradeRead, TradeUpdate } from '@/types/api';

const tradeSchema = z
  .object({
    symbol: z.string().trim().min(1, 'Symbol is required').max(30, 'Symbol is too long'),
    direction: z.enum(['BUY', 'SELL']),
    status: z.enum(['planned', 'open', 'closed']),
    position_size: requiredDecimal('Position size', { positive: true }),
    entry_time: requiredDateTime('Entry time'),
    entry_price: requiredDecimal('Entry price', { positive: true }),
    exit_time: optionalDateTime('Exit time'),
    exit_price: optionalDecimal('Exit price', { positive: true }),
    stop_loss: optionalDecimal('Stop loss', { positive: true }),
    take_profit: optionalDecimal('Take profit', { positive: true }),
    contract_size: optionalDecimal('Contract size', { positive: true }),
    position_id: z.string().trim(),
    market: z.string().trim(),
    timeframe: z.string().trim(),
    session: z.string().trim(),
    setup_name: z.string().trim(),
    strategy_name: z.string().trim(),
    plan_id: z.string().trim(),
    commission: optionalDecimal('Commission'),
    swap: optionalDecimal('Swap'),
    other_fees: optionalDecimal('Other fees'),
    gross_pnl: optionalDecimal('Gross P&L'),
    net_pnl: optionalDecimal('Net P&L'),
    initial_risk_amount: optionalDecimal('Initial risk amount', { positive: true }),
    execution_notes: z.string(),
    tags: z.string(),
  })
  .superRefine((values, ctx) => {
    if (values.status === 'closed') {
      if (!values.exit_time) {
        ctx.addIssue({
          code: 'custom',
          path: ['exit_time'],
          message: 'Exit time is required for a closed trade',
        });
      }
      if (!values.exit_price) {
        ctx.addIssue({
          code: 'custom',
          path: ['exit_price'],
          message: 'Exit price is required for a closed trade',
        });
      }
    } else if (values.exit_time || values.exit_price) {
      if (!values.exit_time) {
        ctx.addIssue({ code: 'custom', path: ['exit_time'], message: 'Enter both exit time and exit price' });
      }
      if (!values.exit_price) {
        ctx.addIssue({
          code: 'custom',
          path: ['exit_price'],
          message: 'Enter both exit time and exit price',
        });
      }
    }
    const entryIso = localInputToIso(values.entry_time);
    const exitIso = localInputToIso(values.exit_time);
    if (entryIso && exitIso && exitIso < entryIso) {
      ctx.addIssue({
        code: 'custom',
        path: ['exit_time'],
        message: 'Exit time must be on or after entry time',
      });
    }
  });

type TradeFormValues = z.infer<typeof tradeSchema>;

const FIELD_NAMES = [
  'symbol',
  'direction',
  'position_size',
  'entry_time',
  'entry_price',
  'exit_time',
  'exit_price',
  'stop_loss',
  'take_profit',
  'contract_size',
  'position_id',
  'market',
  'timeframe',
  'session',
  'setup_name',
  'strategy_name',
  'plan_id',
  'commission',
  'swap',
  'other_fees',
  'gross_pnl',
  'net_pnl',
  'initial_risk_amount',
  'execution_notes',
  'tags',
];

function createDefaults(): TradeFormValues {
  return {
    symbol: '',
    direction: 'BUY',
    status: 'planned',
    position_size: '',
    entry_time: nowLocalInput(),
    entry_price: '',
    exit_time: '',
    exit_price: '',
    stop_loss: '',
    take_profit: '',
    contract_size: '',
    position_id: '',
    market: '',
    timeframe: '',
    session: '',
    setup_name: '',
    strategy_name: '',
    plan_id: '',
    commission: '',
    swap: '',
    other_fees: '',
    gross_pnl: '',
    net_pnl: '',
    initial_risk_amount: '',
    execution_notes: '',
    tags: '',
  };
}

function editDefaults(trade: TradeRead): TradeFormValues {
  return {
    symbol: trade.symbol,
    direction: trade.direction as TradeFormValues['direction'],
    status: (['planned', 'open', 'closed'].includes(trade.status)
      ? trade.status
      : 'planned') as TradeFormValues['status'],
    position_size: trade.position_size ?? '',
    entry_time: isoToLocalInput(trade.entry_time),
    entry_price: trade.entry_price ?? '',
    exit_time: isoToLocalInput(trade.exit_time),
    exit_price: trade.exit_price ?? '',
    stop_loss: trade.stop_loss ?? '',
    take_profit: trade.take_profit ?? '',
    contract_size: trade.contract_size ?? '',
    position_id: trade.position_id ?? '',
    market: trade.market ?? '',
    timeframe: trade.timeframe ?? '',
    session: trade.session ?? '',
    setup_name: trade.setup_name ?? '',
    strategy_name: trade.strategy_name ?? '',
    plan_id: trade.plan_id ?? '',
    commission: trade.commission ?? '',
    swap: trade.swap ?? '',
    other_fees: trade.other_fees ?? '',
    gross_pnl: trade.gross_pnl ?? '',
    net_pnl: trade.net_pnl ?? '',
    initial_risk_amount: trade.initial_risk_amount ?? '',
    execution_notes: trade.execution_notes ?? '',
    tags: (trade.tags ?? []).join(', '),
  };
}

/** Derived values (net P&L, realized R, planned RR, risk %) are computed by the server. */
function buildCreate(values: TradeFormValues, accountId: string): TradeCreate {
  const payload: TradeCreate = {
    account_id: accountId,
    symbol: values.symbol.trim(),
    direction: values.direction,
    position_size: values.position_size.trim(),
    entry_time: localInputToIso(values.entry_time) as string,
    entry_price: values.entry_price.trim(),
    status: values.status,
    position_id: textOrNull(values.position_id),
    market: textOrNull(values.market),
    setup_name: textOrNull(values.setup_name),
    strategy_name: textOrNull(values.strategy_name),
    timeframe: textOrNull(values.timeframe),
    session: textOrNull(values.session),
    plan_id: textOrNull(values.plan_id),
    stop_loss: decimalOrNull(values.stop_loss),
    take_profit: decimalOrNull(values.take_profit),
    contract_size: decimalOrNull(values.contract_size),
    commission: decimalOrNull(values.commission),
    swap: decimalOrNull(values.swap),
    other_fees: decimalOrNull(values.other_fees),
    initial_risk_amount: decimalOrNull(values.initial_risk_amount),
    execution_notes: textOrNull(values.execution_notes),
    tags: splitList(values.tags),
  };
  if (values.status === 'closed') {
    payload.exit_time = localInputToIso(values.exit_time);
    payload.exit_price = decimalOrNull(values.exit_price);
    payload.gross_pnl = decimalOrNull(values.gross_pnl);
    payload.net_pnl = decimalOrNull(values.net_pnl);
  }
  return payload;
}

function buildUpdate(values: TradeFormValues, originalStatus: string): TradeUpdate {
  const payload: TradeUpdate = {
    symbol: values.symbol.trim(),
    direction: values.direction,
    position_size: values.position_size.trim(),
    entry_time: localInputToIso(values.entry_time),
    entry_price: values.entry_price.trim(),
    position_id: textOrNull(values.position_id),
    market: textOrNull(values.market),
    setup_name: textOrNull(values.setup_name),
    strategy_name: textOrNull(values.strategy_name),
    timeframe: textOrNull(values.timeframe),
    session: textOrNull(values.session),
    plan_id: textOrNull(values.plan_id),
    stop_loss: decimalOrNull(values.stop_loss),
    take_profit: decimalOrNull(values.take_profit),
    contract_size: decimalOrNull(values.contract_size),
    commission: decimalOrNull(values.commission),
    swap: decimalOrNull(values.swap),
    other_fees: decimalOrNull(values.other_fees),
    initial_risk_amount: decimalOrNull(values.initial_risk_amount),
    execution_notes: textOrNull(values.execution_notes),
    tags: splitList(values.tags),
  };
  if (originalStatus === 'closed') {
    payload.exit_time = localInputToIso(values.exit_time);
    payload.exit_price = decimalOrNull(values.exit_price);
    payload.gross_pnl = decimalOrNull(values.gross_pnl);
    payload.net_pnl = decimalOrNull(values.net_pnl);
  }
  return payload;
}

export interface TradeFormProps {
  mode: 'create' | 'edit';
  accountId: string;
  accountName: string;
  trade?: TradeRead;
  onDone: (trade: TradeRead) => void;
}

export function TradeForm({ mode, accountId, accountName, trade, onDone }: TradeFormProps) {
  const navigate = useNavigate();
  const isEdit = mode === 'edit' && Boolean(trade);
  const createTrade = useCreateTrade();
  const updateTrade = useUpdateTrade(trade?.trade_id ?? '');
  const plans = usePlans(false);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<TradeFormValues>({
    resolver: zodResolver(tradeSchema),
    defaultValues: isEdit && trade ? editDefaults(trade) : createDefaults(),
  });

  const watchedStatus = watch('status');
  const closedFieldsVisible = isEdit && trade ? trade.status === 'closed' : watchedStatus === 'closed';
  const pending = createTrade.isPending || updateTrade.isPending || isSubmitting;

  async function onSubmit(values: TradeFormValues) {
    setFormError(null);
    try {
      const saved =
        isEdit && trade
          ? await updateTrade.mutateAsync(buildUpdate(values, trade.status))
          : await createTrade.mutateAsync(buildCreate(values, accountId));
      onDone(saved);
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

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
      {formError ? (
        <div
          role="alert"
          className="rounded-lg border border-loss/30 bg-loss-soft px-3 py-2 text-sm text-loss"
        >
          {formError}
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Basics</CardTitle>
          <CardDescription>Instrument, direction, size and classification.</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <FormField label="Account">
            <Input value={accountName} disabled readOnly aria-label="Account" />
          </FormField>
          <FormField label="Symbol" htmlFor="trade-symbol" required error={errors.symbol?.message}>
            <Input
              id="trade-symbol"
              placeholder="e.g. EURUSD"
              {...register('symbol')}
              aria-invalid={Boolean(errors.symbol)}
            />
          </FormField>
          <FormField label="Direction" htmlFor="trade-direction" required error={errors.direction?.message}>
            <Select id="trade-direction" {...register('direction')}>
              <option value="BUY">BUY</option>
              <option value="SELL">SELL</option>
            </Select>
          </FormField>
          {isEdit && trade ? (
            <FormField label="Status" hint="Use the trade page actions to open, close or cancel a trade.">
              <div className="flex h-9 items-center">
                <TradeStatusBadge status={trade.status} />
              </div>
            </FormField>
          ) : (
            <FormField label="Status" htmlFor="trade-status" required error={errors.status?.message}>
              <Select id="trade-status" {...register('status')}>
                <option value="planned">Planned</option>
                <option value="open">Open</option>
                <option value="closed">Closed</option>
              </Select>
            </FormField>
          )}
          <FormField
            label="Position size"
            htmlFor="trade-size"
            required
            error={errors.position_size?.message}
          >
            <Input
              id="trade-size"
              inputMode="decimal"
              placeholder="e.g. 1.5"
              {...register('position_size')}
              aria-invalid={Boolean(errors.position_size)}
            />
          </FormField>
          <FormField
            label="Contract size"
            htmlFor="trade-contract-size"
            error={errors.contract_size?.message}
            hint="Optional, e.g. 100000 for FX lots."
          >
            <Input id="trade-contract-size" inputMode="decimal" {...register('contract_size')} />
          </FormField>
          <FormField label="Market" htmlFor="trade-market" error={errors.market?.message}>
            <Input id="trade-market" placeholder="e.g. forex, crypto, stocks" {...register('market')} />
          </FormField>
          <FormField label="Timeframe" htmlFor="trade-timeframe" error={errors.timeframe?.message}>
            <Input id="trade-timeframe" placeholder="e.g. H1" {...register('timeframe')} />
          </FormField>
          <FormField label="Session" htmlFor="trade-session" error={errors.session?.message}>
            <Input id="trade-session" placeholder="e.g. London" {...register('session')} />
          </FormField>
          <FormField label="Setup" htmlFor="trade-setup" error={errors.setup_name?.message}>
            <Input id="trade-setup" placeholder="Setup name" {...register('setup_name')} />
          </FormField>
          <FormField label="Strategy" htmlFor="trade-strategy" error={errors.strategy_name?.message}>
            <Input id="trade-strategy" placeholder="Strategy name" {...register('strategy_name')} />
          </FormField>
          <FormField label="Trading plan" htmlFor="trade-plan" error={errors.plan_id?.message}>
            <Select id="trade-plan" {...register('plan_id')}>
              <option value="">No plan</option>
              {(plans.data ?? []).map((plan) => (
                <option key={plan.plan_id} value={plan.plan_id}>
                  {plan.name}
                  {plan.is_active ? '' : ' (inactive)'}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField
            label="Position ID"
            htmlFor="trade-position-id"
            error={errors.position_id?.message}
            hint="Broker ticket or position identifier."
          >
            <Input id="trade-position-id" {...register('position_id')} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Entry &amp; levels</CardTitle>
          <CardDescription>
            Entry time is saved as UTC. Stop loss and take profit give the planned reward/risk ratio.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <FormField
            label="Entry time"
            htmlFor="trade-entry-time"
            required
            error={errors.entry_time?.message}
          >
            <Input
              id="trade-entry-time"
              type="datetime-local"
              {...register('entry_time')}
              aria-invalid={Boolean(errors.entry_time)}
            />
          </FormField>
          <FormField
            label="Entry price"
            htmlFor="trade-entry-price"
            required
            error={errors.entry_price?.message}
          >
            <Input
              id="trade-entry-price"
              inputMode="decimal"
              placeholder="e.g. 1.08500"
              {...register('entry_price')}
              aria-invalid={Boolean(errors.entry_price)}
            />
          </FormField>
          <FormField label="Stop loss" htmlFor="trade-stop-loss" error={errors.stop_loss?.message}>
            <Input id="trade-stop-loss" inputMode="decimal" {...register('stop_loss')} />
          </FormField>
          <FormField label="Take profit" htmlFor="trade-take-profit" error={errors.take_profit?.message}>
            <Input id="trade-take-profit" inputMode="decimal" {...register('take_profit')} />
          </FormField>
        </CardContent>
      </Card>

      {closedFieldsVisible ? (
        <Card>
          <CardHeader>
            <CardTitle>Exit &amp; P&amp;L</CardTitle>
            <CardDescription>
              Costs are negative amounts (e.g. -5.00). Net P&amp;L, when provided, must equal gross P&amp;L +
              commission + swap + other fees. Leave P&amp;L empty when the trade has no result yet.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <FormField
              label="Exit time"
              htmlFor="trade-exit-time"
              required={isEdit ? trade?.status === 'closed' : watchedStatus === 'closed'}
              error={errors.exit_time?.message}
            >
              <Input
                id="trade-exit-time"
                type="datetime-local"
                {...register('exit_time')}
                aria-invalid={Boolean(errors.exit_time)}
              />
            </FormField>
            <FormField label="Exit price" htmlFor="trade-exit-price" error={errors.exit_price?.message}>
              <Input
                id="trade-exit-price"
                inputMode="decimal"
                {...register('exit_price')}
                aria-invalid={Boolean(errors.exit_price)}
              />
            </FormField>
            <FormField label="Gross P&L" htmlFor="trade-gross-pnl" error={errors.gross_pnl?.message}>
              <Input id="trade-gross-pnl" inputMode="decimal" {...register('gross_pnl')} />
            </FormField>
            <FormField label="Net P&L" htmlFor="trade-net-pnl" error={errors.net_pnl?.message}>
              <Input id="trade-net-pnl" inputMode="decimal" {...register('net_pnl')} />
            </FormField>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Costs &amp; risk</CardTitle>
          <CardDescription>
            All amounts use the account currency. Costs are negative amounts (e.g. -5.00). Initial risk is the
            amount risked at entry.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <FormField label="Commission" htmlFor="trade-commission" error={errors.commission?.message}>
            <Input id="trade-commission" inputMode="decimal" {...register('commission')} />
          </FormField>
          <FormField label="Swap" htmlFor="trade-swap" error={errors.swap?.message}>
            <Input id="trade-swap" inputMode="decimal" {...register('swap')} />
          </FormField>
          <FormField label="Other fees" htmlFor="trade-other-fees" error={errors.other_fees?.message}>
            <Input id="trade-other-fees" inputMode="decimal" {...register('other_fees')} />
          </FormField>
          <FormField
            label="Initial risk amount"
            htmlFor="trade-risk"
            error={errors.initial_risk_amount?.message}
          >
            <Input id="trade-risk" inputMode="decimal" {...register('initial_risk_amount')} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Notes &amp; tags</CardTitle>
          <CardDescription>
            Tags are matched by name. New tag names are created automatically as custom tags.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3">
          <FormField label="Execution notes" htmlFor="trade-notes" error={errors.execution_notes?.message}>
            <Textarea
              id="trade-notes"
              rows={4}
              placeholder="What happened during execution?"
              {...register('execution_notes')}
            />
          </FormField>
          <FormField
            label="Tags"
            htmlFor="trade-tags"
            error={errors.tags?.message}
            hint="Separate tags with commas, e.g. breakout, London, A+ setup"
          >
            <Input id="trade-tags" {...register('tags')} />
          </FormField>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-end gap-2">
        <Button type="button" variant="secondary" onClick={() => navigate(-1)} disabled={pending}>
          Cancel
        </Button>
        <Button type="submit" loading={pending}>
          {isEdit ? 'Save changes' : 'Create trade'}
        </Button>
      </div>
    </form>
  );
}
