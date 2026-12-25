import { useEffect } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { FormField } from '@/components/ui/form-field';
import { Input, Textarea } from '@/components/ui/input';
import { useCloseTrade } from '@/hooks/useTrades';
import { localInputToIso, nowLocalInput } from '@/lib/dates';
import { applyServerErrors, isApiError } from '@/lib/errors';
import { decimalOrNull, optionalDecimal, requiredDateTime, requiredDecimal, textOrNull } from '@/lib/forms';
import type { TradeClose, TradeRead } from '@/types/api';

const closeSchema = z.object({
  exit_time: requiredDateTime('Exit time'),
  exit_price: requiredDecimal('Exit price', { positive: true }),
  commission: optionalDecimal('Commission'),
  swap: optionalDecimal('Swap'),
  other_fees: optionalDecimal('Other fees'),
  gross_pnl: optionalDecimal('Gross P&L'),
  net_pnl: optionalDecimal('Net P&L'),
  execution_notes: z.string(),
});

type CloseValues = z.infer<typeof closeSchema>;

const FIELD_NAMES = [
  'exit_time',
  'exit_price',
  'commission',
  'swap',
  'other_fees',
  'gross_pnl',
  'net_pnl',
  'execution_notes',
];

function defaults(): CloseValues {
  return {
    exit_time: nowLocalInput(),
    exit_price: '',
    commission: '',
    swap: '',
    other_fees: '',
    gross_pnl: '',
    net_pnl: '',
    execution_notes: '',
  };
}

export interface CloseTradeDialogProps {
  trade: TradeRead;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** Closed trades go through POST /trades/{id}/close, never through PATCH status. */
export function CloseTradeDialog({ trade, open, onOpenChange }: CloseTradeDialogProps) {
  const closeTrade = useCloseTrade(trade.trade_id);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<CloseValues>({
    resolver: zodResolver(closeSchema),
    defaultValues: defaults(),
  });

  useEffect(() => {
    if (open) reset(defaults());
  }, [open, reset]);

  async function onSubmit(values: CloseValues) {
    const payload: TradeClose = {
      exit_time: localInputToIso(values.exit_time) as string,
      exit_price: values.exit_price.trim(),
    };
    const gross = decimalOrNull(values.gross_pnl);
    const net = decimalOrNull(values.net_pnl);
    const commission = decimalOrNull(values.commission);
    const swap = decimalOrNull(values.swap);
    const other = decimalOrNull(values.other_fees);
    const notes = textOrNull(values.execution_notes);
    if (gross !== null) payload.gross_pnl = gross;
    if (net !== null) payload.net_pnl = net;
    if (commission !== null) payload.commission = commission;
    if (swap !== null) payload.swap = swap;
    if (other !== null) payload.other_fees = other;
    if (notes !== null) payload.execution_notes = notes;

    try {
      await closeTrade.mutateAsync(payload);
      onOpenChange(false);
    } catch (error) {
      if (isApiError(error)) {
        applyServerErrors(
          error.fieldErrors,
          FIELD_NAMES,
          setError as unknown as Parameters<typeof applyServerErrors>[2],
        );
      }
    }
  }

  const pending = closeTrade.isPending;

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!pending) onOpenChange(next);
      }}
      title={`Close trade · ${trade.symbol}`}
      description="Enter the exit details. Costs are negative amounts (e.g. -5.00). P&L fields are optional and validated against each other."
      footer={
        <>
          <Button variant="secondary" onClick={() => onOpenChange(false)} disabled={pending}>
            Cancel
          </Button>
          <Button type="submit" form="close-trade-form" loading={pending}>
            Close trade
          </Button>
        </>
      }
    >
      <form
        id="close-trade-form"
        onSubmit={handleSubmit(onSubmit)}
        className="grid grid-cols-1 gap-3 sm:grid-cols-2"
        noValidate
      >
        <FormField label="Exit time" htmlFor="close-exit-time" required error={errors.exit_time?.message}>
          <Input
            id="close-exit-time"
            type="datetime-local"
            {...register('exit_time')}
            aria-invalid={Boolean(errors.exit_time)}
          />
        </FormField>
        <FormField label="Exit price" htmlFor="close-exit-price" required error={errors.exit_price?.message}>
          <Input
            id="close-exit-price"
            inputMode="decimal"
            placeholder="e.g. 1.08450"
            {...register('exit_price')}
            aria-invalid={Boolean(errors.exit_price)}
          />
        </FormField>
        <FormField
          label="Commission"
          htmlFor="close-commission"
          error={errors.commission?.message}
          hint="Negative amount, e.g. -5.00"
        >
          <Input id="close-commission" inputMode="decimal" placeholder="0" {...register('commission')} />
        </FormField>
        <FormField label="Swap" htmlFor="close-swap" error={errors.swap?.message}>
          <Input id="close-swap" inputMode="decimal" placeholder="0" {...register('swap')} />
        </FormField>
        <FormField label="Other fees" htmlFor="close-other-fees" error={errors.other_fees?.message}>
          <Input id="close-other-fees" inputMode="decimal" placeholder="0" {...register('other_fees')} />
        </FormField>
        <FormField
          label="Gross P&L"
          htmlFor="close-gross-pnl"
          error={errors.gross_pnl?.message}
          hint="Optional. Gross result before costs."
        >
          <Input id="close-gross-pnl" inputMode="decimal" {...register('gross_pnl')} />
        </FormField>
        <FormField
          label="Net P&L"
          htmlFor="close-net-pnl"
          error={errors.net_pnl?.message}
          hint="Optional. Must equal gross P&L + commission + swap + other fees."
        >
          <Input id="close-net-pnl" inputMode="decimal" {...register('net_pnl')} />
        </FormField>
        <FormField
          label="Execution notes"
          htmlFor="close-notes"
          error={errors.execution_notes?.message}
          className="sm:col-span-2"
        >
          <Textarea
            id="close-notes"
            rows={3}
            placeholder="How did the exit go?"
            {...register('execution_notes')}
          />
        </FormField>
      </form>
    </Dialog>
  );
}
