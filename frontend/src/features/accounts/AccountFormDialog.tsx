import { useEffect, useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { FormField } from '@/components/ui/form-field';
import { Input, Select, Textarea } from '@/components/ui/input';
import { useCreateAccount, useUpdateAccount } from '@/hooks/useAccounts';
import { applyServerErrors, getErrorMessage, isApiError } from '@/lib/errors';
import { decimalOrNull, optionalDecimal, textOrNull } from '@/lib/forms';
import {
  ACCOUNT_STATUSES,
  ACCOUNT_TYPES,
  type AccountCreate,
  type AccountRead,
  type AccountUpdate,
} from '@/types/api';

const accountSchema = z.object({
  name: z.string().trim().min(1, 'Name is required').max(120, 'Name is too long'),
  broker_or_prop_firm: z.string().trim().max(120, 'Too long'),
  platform: z.string().trim().max(120, 'Too long'),
  currency: z
    .string()
    .trim()
    .regex(/^[A-Za-z]{3}$/, 'Use a 3-letter currency code, e.g. USD'),
  account_type: z.enum(['personal', 'demo', 'prop']),
  status: z.enum(['active', 'paused', 'passed', 'breached', 'closed']),
  evaluation_stage: z.string().trim().max(40, 'Too long'),
  initial_balance: optionalDecimal('Initial balance', { nonNegative: true }),
  initial_equity: optionalDecimal('Initial equity', { nonNegative: true }),
  daily_drawdown_limit: optionalDecimal('Daily drawdown limit', { nonNegative: true }),
  maximum_drawdown_limit: optionalDecimal('Maximum drawdown limit', { nonNegative: true }),
  profit_target: optionalDecimal('Profit target', { nonNegative: true }),
  start_date: z
    .string()
    .refine((value) => value === '' || /^\d{4}-\d{2}-\d{2}$/.test(value), 'Use a valid date'),
  notes: z.string(),
});

type AccountFormValues = z.infer<typeof accountSchema>;

const FIELD_NAMES = [
  'name',
  'broker_or_prop_firm',
  'platform',
  'currency',
  'account_type',
  'status',
  'evaluation_stage',
  'initial_balance',
  'initial_equity',
  'daily_drawdown_limit',
  'maximum_drawdown_limit',
  'profit_target',
  'start_date',
  'notes',
];

function defaults(account?: AccountRead | null): AccountFormValues {
  return {
    name: account?.name ?? '',
    broker_or_prop_firm: account?.broker_or_prop_firm ?? '',
    platform: account?.platform ?? '',
    currency: account?.currency ?? 'USD',
    account_type: (account?.account_type ?? 'personal') as AccountFormValues['account_type'],
    status: (account?.status ?? 'active') as AccountFormValues['status'],
    evaluation_stage: account?.evaluation_stage ?? '',
    initial_balance: account?.initial_balance ?? '',
    initial_equity: account?.initial_equity ?? '',
    daily_drawdown_limit: account?.daily_drawdown_limit ?? '',
    maximum_drawdown_limit: account?.maximum_drawdown_limit ?? '',
    profit_target: account?.profit_target ?? '',
    start_date: account?.start_date ?? '',
    notes: account?.notes ?? '',
  };
}

function buildPayload(values: AccountFormValues): AccountCreate {
  return {
    name: values.name.trim(),
    broker_or_prop_firm: textOrNull(values.broker_or_prop_firm),
    platform: textOrNull(values.platform),
    currency: values.currency.trim().toUpperCase(),
    account_type: values.account_type,
    status: values.status,
    evaluation_stage: textOrNull(values.evaluation_stage),
    initial_balance: decimalOrNull(values.initial_balance),
    initial_equity: decimalOrNull(values.initial_equity),
    daily_drawdown_limit: decimalOrNull(values.daily_drawdown_limit),
    maximum_drawdown_limit: decimalOrNull(values.maximum_drawdown_limit),
    profit_target: decimalOrNull(values.profit_target),
    start_date: values.start_date || null,
    notes: textOrNull(values.notes),
  };
}

export interface AccountFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  account?: AccountRead | null;
  onCreated?: (account: AccountRead) => void;
}

export function AccountFormDialog({ open, onOpenChange, account, onCreated }: AccountFormDialogProps) {
  const isEdit = Boolean(account);
  const createAccount = useCreateAccount();
  const updateAccount = useUpdateAccount();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<AccountFormValues>({
    resolver: zodResolver(accountSchema),
    defaultValues: defaults(account),
  });

  useEffect(() => {
    if (open) {
      setFormError(null);
      reset(defaults(account));
    }
  }, [open, account, reset]);

  const pending = createAccount.isPending || updateAccount.isPending;

  async function onSubmit(values: AccountFormValues) {
    setFormError(null);
    try {
      if (account) {
        await updateAccount.mutateAsync({
          accountId: account.account_id,
          payload: buildPayload(values) as AccountUpdate,
        });
        onOpenChange(false);
      } else {
        const created = await createAccount.mutateAsync(buildPayload(values));
        onCreated?.(created);
        onOpenChange(false);
      }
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
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!pending) onOpenChange(next);
      }}
      title={isEdit ? `Edit account · ${account?.name ?? ''}` : 'New trading account'}
      description="Account settings, limits and starting values. Balances and P&L are calculated by the server."
      className="max-w-2xl"
      footer={
        <>
          <Button variant="secondary" onClick={() => onOpenChange(false)} disabled={pending}>
            Cancel
          </Button>
          <Button type="submit" form="account-form" loading={pending}>
            {isEdit ? 'Save changes' : 'Create account'}
          </Button>
        </>
      }
    >
      <form
        id="account-form"
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="grid grid-cols-1 gap-3 sm:grid-cols-2"
      >
        {formError ? (
          <div
            role="alert"
            className="rounded-lg border border-loss/30 bg-loss-soft px-3 py-2 text-sm text-loss sm:col-span-2"
          >
            {formError}
          </div>
        ) : null}
        <FormField
          label="Name"
          htmlFor="account-name"
          required
          error={errors.name?.message}
          className="sm:col-span-2"
        >
          <Input
            id="account-name"
            placeholder="e.g. Prop Challenge #1"
            {...register('name')}
            aria-invalid={Boolean(errors.name)}
          />
        </FormField>
        <FormField
          label="Broker or prop firm"
          htmlFor="account-broker"
          error={errors.broker_or_prop_firm?.message}
        >
          <Input id="account-broker" {...register('broker_or_prop_firm')} />
        </FormField>
        <FormField label="Platform" htmlFor="account-platform" error={errors.platform?.message}>
          <Input id="account-platform" placeholder="e.g. MT5" {...register('platform')} />
        </FormField>
        <FormField
          label="Currency"
          htmlFor="account-currency"
          required
          error={errors.currency?.message}
          hint="3-letter code, e.g. USD"
        >
          <Input
            id="account-currency"
            maxLength={3}
            {...register('currency')}
            aria-invalid={Boolean(errors.currency)}
          />
        </FormField>
        <FormField label="Account type" htmlFor="account-type" error={errors.account_type?.message}>
          <Select id="account-type" {...register('account_type')}>
            {ACCOUNT_TYPES.map((type) => (
              <option key={type} value={type}>
                {type.charAt(0).toUpperCase() + type.slice(1)}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField
          label="Status"
          htmlFor="account-status"
          error={errors.status?.message}
          hint="Set Closed to archive an account."
        >
          <Select id="account-status" {...register('status')}>
            {ACCOUNT_STATUSES.map((status) => (
              <option key={status} value={status}>
                {status.charAt(0).toUpperCase() + status.slice(1)}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField label="Evaluation stage" htmlFor="account-stage" error={errors.evaluation_stage?.message}>
          <Input id="account-stage" placeholder="e.g. Phase 1" {...register('evaluation_stage')} />
        </FormField>
        <FormField label="Start date" htmlFor="account-start" error={errors.start_date?.message}>
          <Input id="account-start" type="date" {...register('start_date')} />
        </FormField>
        <FormField
          label="Initial balance"
          htmlFor="account-initial-balance"
          error={errors.initial_balance?.message}
        >
          <Input id="account-initial-balance" inputMode="decimal" {...register('initial_balance')} />
        </FormField>
        <FormField
          label="Initial equity"
          htmlFor="account-initial-equity"
          error={errors.initial_equity?.message}
        >
          <Input id="account-initial-equity" inputMode="decimal" {...register('initial_equity')} />
        </FormField>
        <FormField
          label="Daily drawdown limit"
          htmlFor="account-daily-limit"
          error={errors.daily_drawdown_limit?.message}
        >
          <Input id="account-daily-limit" inputMode="decimal" {...register('daily_drawdown_limit')} />
        </FormField>
        <FormField
          label="Maximum drawdown limit"
          htmlFor="account-max-limit"
          error={errors.maximum_drawdown_limit?.message}
        >
          <Input id="account-max-limit" inputMode="decimal" {...register('maximum_drawdown_limit')} />
        </FormField>
        <FormField
          label="Profit target"
          htmlFor="account-profit-target"
          error={errors.profit_target?.message}
          className="sm:col-span-2"
        >
          <Input id="account-profit-target" inputMode="decimal" {...register('profit_target')} />
        </FormField>
        <FormField
          label="Notes"
          htmlFor="account-notes"
          error={errors.notes?.message}
          className="sm:col-span-2"
        >
          <Textarea id="account-notes" rows={3} {...register('notes')} />
        </FormField>
      </form>
    </Dialog>
  );
}
