import Decimal from 'decimal.js';

export type DecimalInput = string | number | Decimal | null | undefined;

/** True when the text is a plain finite decimal (dot separator). */
export function isValidDecimal(value: string): boolean {
  return /^[+-]?(\d+(\.\d*)?|\.\d+)$/.test(value.trim());
}

export function toDecimal(value: DecimalInput): Decimal | null {
  if (value === null || value === undefined) return null;
  if (value instanceof Decimal) return value;
  const text = String(value).trim();
  if (!text || !isValidDecimal(text)) return null;
  try {
    return new Decimal(text);
  } catch {
    return null;
  }
}

const formatters = new Map<string, Intl.NumberFormat>();

function getFormatter(key: string, options: Intl.NumberFormatOptions) {
  const cached = formatters.get(key);
  if (cached) return cached;
  const formatter = new Intl.NumberFormat('en-US', options);
  formatters.set(key, formatter);
  return formatter;
}

/**
 * Format a money value at display precision without ever doing arithmetic in
 * binary floating point. Unknown values are shown as an em dash.
 */
export function formatMoney(
  value: DecimalInput,
  currency?: string | null,
  options: { decimals?: number; signed?: boolean } = {},
): string {
  const decimal = toDecimal(value);
  if (decimal === null) return '—';
  const decimals = options.decimals ?? 2;
  const rounded = decimal.toDecimalPlaces(decimals, Decimal.ROUND_HALF_UP);
  const number = Number(rounded.toFixed(decimals));

  let code: string | undefined;
  if (currency && /^[A-Za-z]{3}$/.test(currency)) {
    try {
      code = new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: currency.toUpperCase(),
      }).resolvedOptions().currency;
    } catch {
      code = undefined;
    }
  }

  if (code) {
    const formatter = getFormatter(`currency:${code}:${decimals}:${options.signed ? 's' : 'a'}`, {
      style: 'currency',
      currency: code,
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
      signDisplay: options.signed ? 'always' : 'auto',
    });
    return formatter.format(number);
  }

  const formatter = getFormatter(`plain:${decimals}:${options.signed ? 's' : 'a'}`, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    signDisplay: options.signed ? 'always' : 'auto',
  });
  return formatter.format(number);
}

/** Format a price with up to five decimals and at least two. */
export function formatPrice(value: DecimalInput): string {
  const decimal = toDecimal(value);
  if (decimal === null) return '—';
  const trimmed = decimal.toFixed(5).replace(/0+$/, '').replace(/\.$/, '');
  const [whole = '0', fraction = ''] = trimmed.split('.');
  const sign = whole.startsWith('-') ? '-' : '';
  const digits = sign ? whole.slice(1) : whole;
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  const frac = fraction.padEnd(2, '0');
  return `${sign}${grouped}.${frac}`;
}

/** Format a ratio or R-multiple (no currency symbol). */
export function formatNumber(
  value: DecimalInput,
  options: { decimals?: number; suffix?: string } = {},
): string {
  const decimal = toDecimal(value);
  if (decimal === null) return '—';
  const decimals = options.decimals ?? 2;
  const rounded = decimal.toDecimalPlaces(decimals, Decimal.ROUND_HALF_UP);
  const number = Number(rounded.toFixed(decimals));
  const formatter = getFormatter(`num:${decimals}`, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return `${formatter.format(number)}${options.suffix ?? ''}`;
}

/** Backend percentages are already in percent units (e.g. 57.14 = 57.14%). */
export function formatPercent(
  value: DecimalInput,
  options: { decimals?: number; signed?: boolean } = {},
): string {
  const decimal = toDecimal(value);
  if (decimal === null) return '—';
  const decimals = options.decimals ?? 2;
  const rounded = decimal.toDecimalPlaces(decimals, Decimal.ROUND_HALF_UP);
  const number = Number(rounded.toFixed(decimals));
  const formatter = getFormatter(`pct:${decimals}:${options.signed ? 's' : 'a'}`, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    signDisplay: options.signed ? 'always' : 'auto',
  });
  return `${formatter.format(number)}%`;
}

/** Tailwind text color class for a P&L value. */
export function pnlTone(value: DecimalInput): string {
  const decimal = toDecimal(value);
  if (decimal === null || decimal.isZero()) return 'text-fg';
  return decimal.isPositive() ? 'text-profit' : 'text-loss';
}

/** Decimal-added sum of API decimal strings (exact). */
export function sumDecimals(values: Array<string | null | undefined>): Decimal {
  return values.reduce<Decimal>((total, value) => total.plus(toDecimal(value) ?? 0), new Decimal(0));
}

/** Format a decimal string for compact chart axis labels. */
export function formatCompact(value: number, currency?: string | null): string {
  const formatter = new Intl.NumberFormat('en-US', {
    notation: 'compact',
    maximumFractionDigits: 1,
  });
  const text = formatter.format(value);
  return currency ? `${currency} ${text}` : text;
}
