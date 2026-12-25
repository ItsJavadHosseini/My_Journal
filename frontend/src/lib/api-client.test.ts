import { describe, expect, it } from 'vitest';
import { ApiError, buildQuery } from '@/lib/api-client';

describe('api client helpers', () => {
  it('builds query strings and skips empty values', () => {
    expect(buildQuery({ a: 1, b: 'x', c: undefined, d: null, e: '', f: false })).toBe('?a=1&b=x&f=false');
    expect(buildQuery()).toBe('');
  });

  it('maps backend validation details to field errors', () => {
    const error = new ApiError({
      status: 422,
      code: 'validation_error',
      message: 'Validation failed',
      details: {
        errors: [
          { loc: ['body', 'entry_price'], message: 'must be positive', type: 'value_error' },
          { loc: ['body', 'symbol'], msg: 'Field required' },
        ],
      },
    });
    expect(error.status).toBe(422);
    expect(error.fieldErrors['body.entry_price']).toBe('must be positive');
    expect(error.fieldErrors['body.symbol']).toBe('Field required');
  });
});
