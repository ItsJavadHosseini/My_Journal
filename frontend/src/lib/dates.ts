export type RangePreset = 'all' | '30d' | '90d' | 'ytd' | 'custom';

export interface DateRangeValue {
  preset: RangePreset;
  startDate?: string;
  endDate?: string;
}

export interface ResolvedRange {
  startDate?: string;
  endDate?: string;
}

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

function toDateInput(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function addDays(date: Date, days: number): Date {
  const result = new Date(date);
  result.setDate(result.getDate() + days);
  return result;
}

/** Convert a date-range selection to the API's date-only query values. */
export function resolveRange(value: DateRangeValue, now = new Date()): ResolvedRange {
  switch (value.preset) {
    case 'all':
      return {};
    case '30d':
      return { startDate: toDateInput(addDays(now, -29)), endDate: toDateInput(now) };
    case '90d':
      return { startDate: toDateInput(addDays(now, -89)), endDate: toDateInput(now) };
    case 'ytd':
      return { startDate: `${now.getFullYear()}-01-01`, endDate: toDateInput(now) };
    case 'custom':
      return {
        startDate: value.startDate || undefined,
        endDate: value.endDate || undefined,
      };
  }
}

export function todayInput(): string {
  return toDateInput(new Date());
}

/**
 * The window of equal length directly before the given date-only bounds.
 * Used to compare KPIs with the previous period via the real stats endpoint.
 */
export function previousPeriod(range: ResolvedRange): { startDate: string; endDate: string } | null {
  if (!range.startDate || !range.endDate) return null;
  const start = new Date(`${range.startDate}T00:00:00Z`);
  const end = new Date(`${range.endDate}T00:00:00Z`);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return null;
  const days = Math.round((end.getTime() - start.getTime()) / 86_400_000) + 1;
  if (days <= 0) return null;
  const previousEnd = addDays(start, -1);
  const previousStart = addDays(start, -days);
  return {
    startDate: `${previousStart.getUTCFullYear()}-${pad(previousStart.getUTCMonth() + 1)}-${pad(previousStart.getUTCDate())}`,
    endDate: `${previousEnd.getUTCFullYear()}-${pad(previousEnd.getUTCMonth() + 1)}-${pad(previousEnd.getUTCDate())}`,
  };
}

/** Current local time as a `datetime-local` input value. */
export function nowLocalInput(): string {
  const now = new Date();
  return `${toDateInput(now)}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

/** Convert a `datetime-local` value to an explicit UTC ISO timestamp. */
export function localInputToIso(value: string): string | null {
  if (!value) return null;
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return null;
  return parsed.toISOString();
}

/** Convert an API timestamp to a `datetime-local` value in local time. */
export function isoToLocalInput(value: string | null | undefined): string {
  if (!value) return '';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '';
  return `${toDateInput(parsed)}T${pad(parsed.getHours())}:${pad(parsed.getMinutes())}`;
}

/** Compact local date-time for tables: `2026-01-05 10:00`. */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '—';
  return `${toDateInput(parsed)} ${pad(parsed.getHours())}:${pad(parsed.getMinutes())}`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  const parsed = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(parsed.getTime())) return '—';
  return toDateInput(parsed);
}

/** Human label for a `YYYY-MM` month key. */
export function formatMonth(period: string): string {
  const parsed = new Date(`${period}-01T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return period;
  return new Intl.DateTimeFormat('en-US', { month: 'short', year: 'numeric' }).format(parsed);
}

/** Short axis label for a `YYYY-MM-DD` day key. */
export function formatShortDay(period: string): string {
  const parsed = new Date(`${period}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return period;
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(parsed);
}

export function formatRangeLabel(range: DateRangeValue): string {
  if (range.preset === 'all') return 'All time';
  if (range.preset === '30d') return 'Last 30 days';
  if (range.preset === '90d') return 'Last 90 days';
  if (range.preset === 'ytd') return 'Year to date';
  const start = range.startDate ? formatDate(range.startDate) : '…';
  const end = range.endDate ? formatDate(range.endDate) : '…';
  return `${start} → ${end}`;
}
