import { ApiError } from '@/lib/api-client';

/** Human-readable message for any failure thrown by the API layer. */
export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error && error.message) return error.message;
  return 'Something went wrong. Try again.';
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

/** Map backend field names onto form field names and apply them to RHF. */
export function applyServerErrors(
  fieldErrors: Record<string, string>,
  formFieldNames: readonly string[],
  setError: (name: never, error: { type: string; message: string }) => void,
): boolean {
  let applied = false;
  for (const [location, message] of Object.entries(fieldErrors)) {
    const key = location.split('.').pop() ?? location;
    if (formFieldNames.includes(key)) {
      setError(key as never, { type: 'server', message });
      applied = true;
    }
  }
  return applied;
}
