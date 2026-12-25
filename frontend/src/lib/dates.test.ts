import { describe, expect, it } from 'vitest';
import {
  formatDate,
  formatDateTime,
  formatMonth,
  formatShortDay,
  isoToLocalInput,
  localInputToIso,
  previousPeriod,
  resolveRange,
} from '@/lib/dates';

describe('date helpers', () => {
  const now = new Date(2026, 5, 15, 12, 0, 0);

  it('resolves presets to date-only bounds', () => {
    expect(resolveRange({ preset: 'all' }, now)).toEqual({});
    expect(resolveRange({ preset: '30d' }, now)).toEqual({ startDate: '2026-05-17', endDate: '2026-06-15' });
    expect(resolveRange({ preset: '90d' }, now)).toEqual({ startDate: '2026-03-18', endDate: '2026-06-15' });
    expect(resolveRange({ preset: 'ytd' }, now)).toEqual({ startDate: '2026-01-01', endDate: '2026-06-15' });
    expect(resolveRange({ preset: 'custom', startDate: '2026-01-01', endDate: '2026-01-31' }, now)).toEqual({
      startDate: '2026-01-01',
      endDate: '2026-01-31',
    });
  });

  it('computes the equal-length window before a bounded range', () => {
    expect(previousPeriod({ startDate: '2026-03-01', endDate: '2026-03-10' })).toEqual({
      startDate: '2026-02-19',
      endDate: '2026-02-28',
    });
    expect(previousPeriod({})).toBeNull();
    expect(previousPeriod({ startDate: '2026-03-01' })).toBeNull();
  });

  it('converts datetime-local values to UTC ISO and back', () => {
    const iso = localInputToIso('2026-03-01T10:30');
    expect(iso).toBe(new Date(2026, 2, 1, 10, 30).toISOString());
    expect(iso?.endsWith('Z')).toBe(true);
    expect(iso ? isoToLocalInput(iso) : null).toBe('2026-03-01T10:30');
    expect(localInputToIso('')).toBeNull();
    expect(isoToLocalInput(null)).toBe('');
  });

  it('formats dates for display', () => {
    expect(formatDateTime(null)).toBe('—');
    expect(formatDate('2026-03-01')).toBe('2026-03-01');
    expect(formatMonth('2026-03')).toBe('Mar 2026');
    expect(formatShortDay('2026-03-05')).toBe('Mar 5');
    const iso = new Date(2026, 2, 1, 10, 30).toISOString();
    expect(formatDateTime(iso)).toBe('2026-03-01 10:30');
  });
});
