import { useEffect, useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { FormField } from '@/components/ui/form-field';
import { Input, Textarea } from '@/components/ui/input';
import { Switch } from '@/components/ui/switch';
import { useCreatePlan, useUpdatePlan } from '@/hooks/usePlans';
import { applyServerErrors, getErrorMessage, isApiError } from '@/lib/errors';
import {
  decimalOrNull,
  intOrNull,
  optionalDecimal,
  optionalInteger,
  splitList,
  textOrNull,
} from '@/lib/forms';
import type { TradingPlanCreate, TradingPlanRead, TradingPlanUpdate } from '@/types/api';

const planSchema = z.object({
  name: z.string().trim().min(1, 'Name is required').max(160, 'Name is too long'),
  description: z.string(),
  markets: z.string(),
  allowed_sessions: z.string(),
  setup_criteria: z.string(),
  entry_rules: z.string(),
  exit_rules: z.string(),
  stop_loss_rules: z.string(),
  position_sizing_rules: z.string(),
  risk_per_trade_limit: optionalDecimal('Risk per trade limit', { nonNegative: true }),
  daily_loss_limit: optionalDecimal('Daily loss limit', { nonNegative: true }),
  max_simultaneous_positions: optionalInteger('Max simultaneous positions', 1),
  is_active: z.boolean(),
});

type PlanFormValues = z.infer<typeof planSchema>;

const FIELD_NAMES = [
  'name',
  'description',
  'markets',
  'allowed_sessions',
  'setup_criteria',
  'entry_rules',
  'exit_rules',
  'stop_loss_rules',
  'position_sizing_rules',
  'risk_per_trade_limit',
  'daily_loss_limit',
  'max_simultaneous_positions',
  'is_active',
];

function defaults(plan?: TradingPlanRead | null): PlanFormValues {
  return {
    name: plan?.name ?? '',
    description: plan?.description ?? '',
    markets: plan?.markets.join(', ') ?? '',
    allowed_sessions: plan?.allowed_sessions.join(', ') ?? '',
    setup_criteria: plan?.setup_criteria ?? '',
    entry_rules: plan?.entry_rules ?? '',
    exit_rules: plan?.exit_rules ?? '',
    stop_loss_rules: plan?.stop_loss_rules ?? '',
    position_sizing_rules: plan?.position_sizing_rules ?? '',
    risk_per_trade_limit: plan?.risk_per_trade_limit ?? '',
    daily_loss_limit: plan?.daily_loss_limit ?? '',
    max_simultaneous_positions:
      plan?.max_simultaneous_positions != null ? String(plan.max_simultaneous_positions) : '',
    is_active: plan?.is_active ?? true,
  };
}

function buildPayload(values: PlanFormValues): TradingPlanCreate {
  return {
    name: values.name.trim(),
    description: textOrNull(values.description),
    markets: splitList(values.markets),
    allowed_sessions: splitList(values.allowed_sessions),
    setup_criteria: textOrNull(values.setup_criteria),
    entry_rules: textOrNull(values.entry_rules),
    exit_rules: textOrNull(values.exit_rules),
    stop_loss_rules: textOrNull(values.stop_loss_rules),
    position_sizing_rules: textOrNull(values.position_sizing_rules),
    risk_per_trade_limit: decimalOrNull(values.risk_per_trade_limit),
    daily_loss_limit: decimalOrNull(values.daily_loss_limit),
    max_simultaneous_positions: intOrNull(values.max_simultaneous_positions),
    is_active: values.is_active,
  };
}

export interface PlanFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  plan?: TradingPlanRead | null;
}

export function PlanFormDialog({ open, onOpenChange, plan }: PlanFormDialogProps) {
  const isEdit = Boolean(plan);
  const createPlan = useCreatePlan();
  const updatePlan = useUpdatePlan();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    setError,
    formState: { errors },
  } = useForm<PlanFormValues>({
    resolver: zodResolver(planSchema),
    defaultValues: defaults(plan),
  });

  useEffect(() => {
    if (open) {
      setFormError(null);
      reset(defaults(plan));
    }
  }, [open, plan, reset]);

  const pending = createPlan.isPending || updatePlan.isPending;

  async function onSubmit(values: PlanFormValues) {
    setFormError(null);
    try {
      if (plan) {
        await updatePlan.mutateAsync({
          planId: plan.plan_id,
          payload: buildPayload(values) as TradingPlanUpdate,
        });
      } else {
        await createPlan.mutateAsync(buildPayload(values));
      }
      onOpenChange(false);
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
      title={isEdit ? `Edit plan · ${plan?.name ?? ''}` : 'New trading plan'}
      description="Plans describe your rules. Trades and the risk check can reference a plan."
      className="max-w-2xl"
      footer={
        <>
          <Button variant="secondary" onClick={() => onOpenChange(false)} disabled={pending}>
            Cancel
          </Button>
          <Button type="submit" form="plan-form" loading={pending}>
            {isEdit ? 'Save changes' : 'Create plan'}
          </Button>
        </>
      }
    >
      <form
        id="plan-form"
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
          htmlFor="plan-name"
          required
          error={errors.name?.message}
          className="sm:col-span-2"
        >
          <Input
            id="plan-name"
            placeholder="e.g. London breakout"
            {...register('name')}
            aria-invalid={Boolean(errors.name)}
          />
        </FormField>
        <FormField label="Description" htmlFor="plan-description" className="sm:col-span-2">
          <Textarea id="plan-description" rows={2} {...register('description')} />
        </FormField>
        <FormField label="Markets" htmlFor="plan-markets" hint="Comma separated, e.g. EURUSD, GBPUSD, XAUUSD">
          <Input id="plan-markets" {...register('markets')} />
        </FormField>
        <FormField
          label="Allowed sessions"
          htmlFor="plan-sessions"
          hint="Comma separated, e.g. London, New York"
        >
          <Input id="plan-sessions" {...register('allowed_sessions')} />
        </FormField>
        <FormField label="Setup criteria" htmlFor="plan-setup" className="sm:col-span-2">
          <Textarea id="plan-setup" rows={2} {...register('setup_criteria')} />
        </FormField>
        <FormField label="Entry rules" htmlFor="plan-entry" className="sm:col-span-2">
          <Textarea id="plan-entry" rows={2} {...register('entry_rules')} />
        </FormField>
        <FormField label="Exit rules" htmlFor="plan-exit" className="sm:col-span-2">
          <Textarea id="plan-exit" rows={2} {...register('exit_rules')} />
        </FormField>
        <FormField label="Stop loss rules" htmlFor="plan-stop" className="sm:col-span-2">
          <Textarea id="plan-stop" rows={2} {...register('stop_loss_rules')} />
        </FormField>
        <FormField label="Position sizing rules" htmlFor="plan-sizing" className="sm:col-span-2">
          <Textarea id="plan-sizing" rows={2} {...register('position_sizing_rules')} />
        </FormField>
        <FormField
          label="Risk per trade limit"
          htmlFor="plan-risk-limit"
          error={errors.risk_per_trade_limit?.message}
        >
          <Input id="plan-risk-limit" inputMode="decimal" {...register('risk_per_trade_limit')} />
        </FormField>
        <FormField
          label="Daily loss limit"
          htmlFor="plan-daily-limit"
          error={errors.daily_loss_limit?.message}
        >
          <Input id="plan-daily-limit" inputMode="decimal" {...register('daily_loss_limit')} />
        </FormField>
        <FormField
          label="Max simultaneous positions"
          htmlFor="plan-max-positions"
          error={errors.max_simultaneous_positions?.message}
        >
          <Input id="plan-max-positions" inputMode="numeric" {...register('max_simultaneous_positions')} />
        </FormField>
        <div className="flex items-center gap-2 pt-5">
          <Switch
            id="plan-active"
            checked={watch('is_active')}
            onCheckedChange={(checked) => setValue('is_active', checked, { shouldDirty: true })}
            aria-label="Plan is active"
          />
          <label htmlFor="plan-active" className="text-sm text-fg">
            Active plan
          </label>
        </div>
      </form>
    </Dialog>
  );
}
