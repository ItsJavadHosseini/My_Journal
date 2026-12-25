import { z } from 'zod';
import { isValidDecimal, toDecimal } from '@/lib/money';
import { localInputToIso } from '@/lib/dates';

/** Required plain decimal string (dot separator). */
export function requiredDecimal(label: string, options: { positive?: boolean; nonNegative?: boolean } = {}) {
  return z
    .string()
    .trim()
    .min(1, `${label} is required`)
    .refine((value) => isValidDecimal(value), `${label} must be a number (use . as separator)`)
    .refine(
      (value) => {
        if (!options.positive && !options.nonNegative) return true;
        const decimal = toDecimal(value);
        if (!decimal) return false;
        return options.positive ? decimal.gt(0) : decimal.gte(0);
      },
      options.positive ? `${label} must be greater than zero` : `${label} must be zero or greater`,
    );
}

/** Optional decimal string; an empty value means "not provided". */
export function optionalDecimal(label: string, options: { positive?: boolean; nonNegative?: boolean } = {}) {
  return z
    .string()
    .trim()
    .refine(
      (value) => value === '' || isValidDecimal(value),
      `${label} must be a number (use . as separator)`,
    )
    .refine(
      (value) => {
        if (value === '' || (!options.positive && !options.nonNegative)) return true;
        const decimal = toDecimal(value);
        if (!decimal) return false;
        return options.positive ? decimal.gt(0) : decimal.gte(0);
      },
      options.positive ? `${label} must be greater than zero` : `${label} must be zero or greater`,
    );
}

/** Required local date-time input (`datetime-local`). */
export function requiredDateTime(label: string) {
  return z
    .string()
    .min(1, `${label} is required`)
    .refine((value) => localInputToIso(value) !== null, `${label} must be a valid date and time`);
}

/** Optional local date-time input (`datetime-local`). */
export function optionalDateTime(label: string) {
  return z
    .string()
    .refine(
      (value) => value === '' || localInputToIso(value) !== null,
      `${label} must be a valid date and time`,
    );
}

/** Optional integer within bounds, kept as a string in the form. */
export function optionalInteger(label: string, min: number, max?: number) {
  return z
    .string()
    .trim()
    .refine((value) => value === '' || /^-?\d+$/.test(value), `${label} must be a whole number`)
    .refine(
      (value) => {
        if (value === '') return true;
        const number = Number(value);
        if (number < min) return false;
        if (max !== undefined && number > max) return false;
        return true;
      },
      max !== undefined ? `${label} must be between ${min} and ${max}` : `${label} must be at least ${min}`,
    );
}

export function isUuid(value: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value.trim());
}

export function decimalOrNull(value: string | undefined | null): string | null {
  const text = (value ?? '').trim();
  return text === '' ? null : text;
}

export function textOrNull(value: string | undefined | null): string | null {
  const text = (value ?? '').trim();
  return text === '' ? null : text;
}

export function intOrNull(value: string | undefined | null): number | null {
  const text = (value ?? '').trim();
  if (text === '') return null;
  const parsed = Number.parseInt(text, 10);
  return Number.isNaN(parsed) ? null : parsed;
}

/** Split a comma, semicolon or newline separated text field into unique values. */
export function splitList(value: string): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const part of value.split(/[,;\n]/)) {
    const item = part.trim();
    if (!item) continue;
    const key = item.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(item);
  }
  return result;
}
