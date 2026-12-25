import { useEffect } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { FormField } from '@/components/ui/form-field';
import { Input, Textarea } from '@/components/ui/input';
import { useCreateSnapshot } from '@/hooks/useAccounts';
import { localInputToIso, nowLocalInput } from '@/lib/dates';
import { applyServerErrors, isApiError } from '@/lib/errors';
import { decimalOrNull, optionalDecimal, requiredDateTime, textOrNull } from '@/lib/forms';
import type { AccountRead, BalanceSnapshotCreate } from '@/types/api';

const snapshotSchema = z.object({
  snapshot_time: requiredDateTime('Snapshot time'),
  balance: optionalDecimal('Balance'),
  equity: optionalDecimal('Equity'),
  realized_pnl: optionalDecimal('Realized P&L'),
  note: z.string().max(500, 'Note is too long'),
});

type SnapshotValues = z.infer<typeof snapshotSchema>;

const FIELD_NAMES = ['snapshot_time', 'balance', 'equity', 'realized_pnl', 'note'];

function defaults(): SnapshotValues {
  return { snapshot_time: nowLocalInput(), balance: '', equity: '', realized_pnl: '', note: '' };
}

export interface SnapshotDialogProps {
  account: AccountRead | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function SnapshotDialog({ account, open, onOpenChange }: SnapshotDialogProps) {
  const createSnapshot = useCreateSnapshot(account?.account_id ?? null);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<SnapshotValues>({ resolver: zodResolver(snapshotSchema), defaultValues: defaults() });

  useEffect(() => {
    if (open) reset(defaults());
  }, [open, reset]);

  const pending = createSnapshot.isPending;

  async function onSubmit(values: SnapshotValues) {
    const payload: BalanceSnapshotCreate = {
      snapshot_time: localInputToIso(values.snapshot_time) as string,
      source: 'manual',
      balance: decimalOrNull(values.balance),
      equity: decimalOrNull(values.equity),
      realized_pnl: decimalOrNull(values.realized_pnl),
      note: textOrNull(values.note),
    };
    try {
      await createSnapshot.mutateAsync(payload);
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

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!pending) onOpenChange(next);
      }}
      title={`Balance snapshot · ${account?.name ?? ''}`}
      description="Snapshots feed the equity curve when the source is set to Balance snapshots."
      footer={
        <>
          <Button variant="secondary" onClick={() => onOpenChange(false)} disabled={pending}>
            Cancel
          </Button>
          <Button type="submit" form="snapshot-form" loading={pending}>
            Save snapshot
          </Button>
        </>
      }
    >
      <form
        id="snapshot-form"
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="grid grid-cols-1 gap-3 sm:grid-cols-2"
      >
        <FormField
          label="Snapshot time"
          htmlFor="snapshot-time"
          required
          error={errors.snapshot_time?.message}
          className="sm:col-span-2"
        >
          <Input id="snapshot-time" type="datetime-local" {...register('snapshot_time')} />
        </FormField>
        <FormField label="Balance" htmlFor="snapshot-balance" error={errors.balance?.message}>
          <Input id="snapshot-balance" inputMode="decimal" {...register('balance')} />
        </FormField>
        <FormField label="Equity" htmlFor="snapshot-equity" error={errors.equity?.message}>
          <Input id="snapshot-equity" inputMode="decimal" {...register('equity')} />
        </FormField>
        <FormField
          label="Realized P&L"
          htmlFor="snapshot-realized"
          error={errors.realized_pnl?.message}
          className="sm:col-span-2"
        >
          <Input id="snapshot-realized" inputMode="decimal" {...register('realized_pnl')} />
        </FormField>
        <FormField
          label="Note"
          htmlFor="snapshot-note"
          error={errors.note?.message}
          className="sm:col-span-2"
        >
          <Textarea id="snapshot-note" rows={2} {...register('note')} />
        </FormField>
      </form>
    </Dialog>
  );
}
