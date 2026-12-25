import { describe, expect, it } from 'vitest';
import {
  formatCompact,
  formatMoney,
  formatNumber,
  formatPercent,
  formatPrice,
  isValidDecimal,
  pnlTone,
  sumDecimals,
  toDecimal,
} from '@/lib/money';

describe('money helpers', () => {
  it('accepts only plain decimal strings', () => {
    expect(isValidDecimal('123.45')).toBe(true);
    expect(isValidDecimal('-0.5')).toBe(true);
    expect(isValidDecimal('.5')).toBe(true);
    expect(isValidDecimal('1,5')).toBe(false);
    expect(isValidDecimal('1e5')).toBe(false);
    expect(isValidDecimal('abc')).toBe(false);
    expect(isValidDecimal('')).toBe(false);
  });

  it('parses decimals exactly', () => {
    expect(toDecimal('1.10')?.toString()).toBe('1.1');
    expect(
      toDecimal('0.1')
        ?.plus(toDecimal('0.2') ?? 0)
        .toString(),
    ).toBe('0.3');
    expect(toDecimal('nope')).toBeNull();
    expect(toDecimal(null)).toBeNull();
  });

  it('formats money with the account currency and optional sign', () => {
    expect(formatMoney('1250.5', 'USD')).toBe('$1,250.50');
    expect(formatMoney('1250.00', 'USD', { signed: true })).toBe('+$1,250.00');
    expect(formatMoney('-20', 'USD', { signed: true })).toBe('-$20.00');
    expect(formatMoney(null, 'USD')).toBe('—');
    expect(formatMoney('10.5', null)).toBe('10.50');
  });

  it('rounds half up at display precision without float drift', () => {
    expect(formatMoney('0.005', 'USD')).toBe('$0.01');
    expect(formatMoney('2.675', 'USD')).toBe('$2.68');
  });

  it('formats prices with two to five decimals', () => {
    expect(formatPrice('1.085')).toBe('1.085');
    expect(formatPrice('1.0850')).toBe('1.085');
    expect(formatPrice('100')).toBe('100.00');
    expect(formatPrice('1.234567')).toBe('1.23457');
    expect(formatPrice('1234.5')).toBe('1,234.50');
    expect(formatPrice(null)).toBe('—');
  });

  it('treats backend percentages as percent units', () => {
    expect(formatPercent('57.14')).toBe('57.14%');
    expect(formatPercent('5', { signed: true, decimals: 1 })).toBe('+5.0%');
    expect(formatPercent(null)).toBe('—');
  });

  it('formats ratios and R multiples', () => {
    expect(formatNumber('2.345', { suffix: 'R' })).toBe('2.35R');
    expect(formatNumber(null)).toBe('—');
  });

  it('adds decimal strings exactly', () => {
    expect(sumDecimals(['0.1', '0.2']).toString()).toBe('0.3');
    expect(sumDecimals([null, '1.25']).toString()).toBe('1.25');
  });

  it('assigns P&L colors', () => {
    expect(pnlTone('1')).toBe('text-profit');
    expect(pnlTone('-1')).toBe('text-loss');
    expect(pnlTone('0')).toBe('text-fg');
    expect(pnlTone(null)).toBe('text-fg');
  });

  it('formats compact axis values', () => {
    expect(formatCompact(1500, 'USD')).toBe('USD 1.5K');
    expect(formatCompact(1500)).toBe('1.5K');
  });
});
