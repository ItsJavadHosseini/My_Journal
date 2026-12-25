import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { FormField } from '@/components/ui/form-field';
import { Input, Select, Textarea } from '@/components/ui/input';
import { useCreateJournalEntry, useUpdateJournalEntry } from '@/hooks/useJournal';
import { formatDateTime } from '@/lib/dates';
import { applyServerErrors, getErrorMessage, isApiError } from '@/lib/errors';
import { intOrNull, splitList, textOrNull } from '@/lib/forms';
import type { JournalEntryCreate, JournalEntryRead, JournalEntryUpdate, TradeRead } from '@/types/api';

const journalSchema = z.object({
  trade_id: z.string().trim().min(1, 'Select a trade'),
  pre_trade_thesis: z.string(),
  market_context: z.string(),
  entry_rationale: z.string(),
  exit_rationale: z.string(),
  emotions_before: z.string(),
  emotions_during: z.string(),
  discipline_score: z.enum(['', '1', '2', '3', '4', '5']),
  rule_violations: z.string(),
  lessons_learned: z.string(),
  screenshot_reference: z.string().max(512, 'Must be 512 characters or less'),
  tags: z.string(),
});

type JournalFormValues = z.infer<typeof journalSchema>;

const FIELD_NAMES = [
  'trade_id',
  'pre_trade_thesis',
  'market_context',
  'entry_rationale',
  'exit_rationale',
  'emotions_before',
  'emotions_during',
  'discipline_score',
  'rule_violations',
  'lessons_learned',
  'screenshot_reference',
  'tags',
];

function defaults(entry?: JournalEntryRead | null, presetTradeId = ''): JournalFormValues {
  return {
    trade_id: entry?.trade_id ?? presetTradeId,
    pre_trade_thesis: entry?.pre_trade_thesis ?? '',
    market_context: entry?.market_context ?? '',
    entry_rationale: entry?.entry_rationale ?? '',
    exit_rationale: entry?.exit_rationale ?? '',
    emotions_before: entry?.emotions_before ?? '',
    emotions_during: entry?.emotions_during ?? '',
    discipline_score:
      entry?.discipline_score != null
        ? (String(entry.discipline_score) as JournalFormValues['discipline_score'])
        : '',
    rule_violations: entry?.rule_violations.join(', ') ?? '',
    lessons_learned: entry?.lessons_learned ?? '',
    screenshot_reference: entry?.screenshot_reference ?? '',
    tags: (entry?.tags ?? []).join(', '),
  };
}

function buildCreate(values: JournalFormValues): JournalEntryCreate {
  return {
    trade_id: values.trade_id.trim(),
    pre_trade_thesis: textOrNull(values.pre_trade_thesis),
    market_context: textOrNull(values.market_context),
    entry_rationale: textOrNull(values.entry_rationale),
    exit_rationale: textOrNull(values.exit_rationale),
    emotions_before: textOrNull(values.emotions_before),
    emotions_during: textOrNull(values.emotions_during),
    discipline_score: intOrNull(values.discipline_score),
    rule_violations: splitList(values.rule_violations),
    lessons_learned: textOrNull(values.lessons_learned),
    screenshot_reference: textOrNull(values.screenshot_reference),
    tags: splitList(values.tags),
  };
}

function buildUpdate(values: JournalFormValues): JournalEntryUpdate {
  return {
    pre_trade_thesis: textOrNull(values.pre_trade_thesis),
    market_context: textOrNull(values.market_context),
    entry_rationale: textOrNull(values.entry_rationale),
    exit_rationale: textOrNull(values.exit_rationale),
    emotions_before: textOrNull(values.emotions_before),
    emotions_during: textOrNull(values.emotions_during),
    discipline_score: intOrNull(values.discipline_score),
    rule_violations: splitList(values.rule_violations),
    lessons_learned: textOrNull(values.lessons_learned),
    screenshot_reference: textOrNull(values.screenshot_reference),
    tags: splitList(values.tags),
  };
}

export interface JournalFormProps {
  mode: 'create' | 'edit';
  entry?: JournalEntryRead;
  presetTradeId?: string;
  /** Trades available for linking when creating an entry. */
  trades?: TradeRead[];
}

export function JournalForm({ mode, entry, presetTradeId, trades }: JournalFormProps) {
  const navigate = useNavigate();
  const isEdit = mode === 'edit' && Boolean(entry);
  const createEntry = useCreateJournalEntry();
  const updateEntry = useUpdateJournalEntry(entry?.entry_id ?? '');
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<JournalFormValues>({
    resolver: zodResolver(journalSchema),
    defaultValues: defaults(entry, presetTradeId),
  });

  const pending = createEntry.isPending || updateEntry.isPending;

  async function onSubmit(values: JournalFormValues) {
    setFormError(null);
    try {
      const saved =
        isEdit && entry
          ? await updateEntry.mutateAsync(buildUpdate(values))
          : await createEntry.mutateAsync(buildCreate(values));
      navigate(`/journal/${saved.entry_id}`);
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
          <CardTitle>Trade &amp; preparation</CardTitle>
          <CardDescription>
            {isEdit
              ? 'Each journal entry belongs to one trade. The linked trade cannot be changed.'
              : 'Pick the trade this reflection belongs to. The API allows one entry per trade.'}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <FormField
            label="Trade"
            htmlFor="journal-trade"
            required
            error={errors.trade_id?.message}
            hint={isEdit ? undefined : 'Only the latest 100 trades of the selected account are listed.'}
          >
            {isEdit ? (
              <Input id="journal-trade" value={entry?.trade_id ?? ''} disabled readOnly />
            ) : (
              <Select id="journal-trade" {...register('trade_id')} aria-invalid={Boolean(errors.trade_id)}>
                <option value="">Select a trade…</option>
                {(trades ?? []).map((trade) => (
                  <option key={trade.trade_id} value={trade.trade_id}>
                    {trade.symbol} · {trade.direction} · {formatDateTime(trade.entry_time)} · {trade.status}
                  </option>
                ))}
              </Select>
            )}
          </FormField>
          <FormField
            label="Discipline score"
            htmlFor="journal-discipline"
            error={errors.discipline_score?.message}
            hint="1 = poor discipline, 5 = followed the plan fully."
          >
            <Select id="journal-discipline" {...register('discipline_score')}>
              <option value="">Not rated</option>
              <option value="1">1</option>
              <option value="2">2</option>
              <option value="3">3</option>
              <option value="4">4</option>
              <option value="5">5</option>
            </Select>
          </FormField>
          <FormField label="Pre-trade thesis" htmlFor="journal-thesis">
            <Textarea
              id="journal-thesis"
              rows={3}
              placeholder="What was the idea before entering?"
              {...register('pre_trade_thesis')}
            />
          </FormField>
          <FormField label="Market context" htmlFor="journal-context">
            <Textarea
              id="journal-context"
              rows={3}
              placeholder="Trend, levels, news, volatility…"
              {...register('market_context')}
            />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Execution &amp; emotions</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <FormField label="Entry rationale" htmlFor="journal-entry-rationale">
            <Textarea id="journal-entry-rationale" rows={3} {...register('entry_rationale')} />
          </FormField>
          <FormField label="Exit rationale" htmlFor="journal-exit-rationale">
            <Textarea id="journal-exit-rationale" rows={3} {...register('exit_rationale')} />
          </FormField>
          <FormField label="Emotions before" htmlFor="journal-emotions-before">
            <Textarea id="journal-emotions-before" rows={2} {...register('emotions_before')} />
          </FormField>
          <FormField label="Emotions during" htmlFor="journal-emotions-during">
            <Textarea id="journal-emotions-during" rows={2} {...register('emotions_during')} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Review</CardTitle>
          <CardDescription>Rule violations feed the analytics rule-violation report.</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <FormField
            label="Rule violations"
            htmlFor="journal-violations"
            hint="Comma separated, e.g. moved stop loss, oversized position"
          >
            <Input id="journal-violations" {...register('rule_violations')} />
          </FormField>
          <FormField label="Tags" htmlFor="journal-tags" hint="Comma separated labels for this entry.">
            <Input id="journal-tags" {...register('tags')} />
          </FormField>
          <FormField label="Lessons learned" htmlFor="journal-lessons" className="lg:col-span-2">
            <Textarea id="journal-lessons" rows={3} {...register('lessons_learned')} />
          </FormField>
          <FormField
            label="Screenshot reference"
            htmlFor="journal-screenshot"
            error={errors.screenshot_reference?.message}
            hint="A URL or a file name. The image itself is not uploaded."
            className="lg:col-span-2"
          >
            <Input id="journal-screenshot" {...register('screenshot_reference')} />
          </FormField>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-end gap-2">
        <Button type="button" variant="secondary" onClick={() => navigate(-1)} disabled={pending}>
          Cancel
        </Button>
        <Button type="submit" loading={pending}>
          {isEdit ? 'Save changes' : 'Create journal entry'}
        </Button>
      </div>
    </form>
  );
}
