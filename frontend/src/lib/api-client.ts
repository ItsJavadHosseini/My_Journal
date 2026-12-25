/**
 * Central API client.
 *
 * - Base URL: VITE_API_BASE_URL (default: /api/v1, proxied to FastAPI).
 * - Errors: the backend returns { error: { code, message, details } }.
 * - Timeout: every request is aborted after 20 seconds by default.
 * - In-flight GET requests with the same URL are shared to avoid duplicates.
 */

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '');

export interface ApiFieldError {
  loc: string;
  message: string;
  type?: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly fieldErrors: Record<string, string>;

  constructor(params: { status: number; code: string; message: string; details?: Record<string, unknown> }) {
    super(params.message);
    this.name = 'ApiError';
    this.status = params.status;
    this.code = params.code;
    this.details = params.details ?? {};
    this.fieldErrors = extractFieldErrors(this.details);
  }
}

export type QueryValue = string | number | boolean | null | undefined;

export function buildQuery(params?: Record<string, QueryValue>): string {
  if (!params) return '';
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined) continue;
    if (typeof value === 'string' && value.trim() === '') continue;
    search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : '';
}

function extractFieldErrors(details: Record<string, unknown>): Record<string, string> {
  const result: Record<string, string> = {};
  const raw = details.errors;
  if (!Array.isArray(raw)) return result;
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue;
    const entry = item as { loc?: unknown; msg?: unknown; message?: unknown };
    let loc: string;
    if (Array.isArray(entry.loc)) {
      loc = entry.loc.map(String).join('.');
    } else if (typeof entry.loc === 'string') {
      loc = entry.loc;
    } else {
      loc = '';
    }
    const message = String(entry.message ?? entry.msg ?? 'Invalid value');
    if (loc && !(loc in result)) result[loc] = message;
  }
  return result;
}

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}

async function parseError(response: Response): Promise<ApiError> {
  let payload: ErrorEnvelope | null;
  try {
    payload = (await response.json()) as ErrorEnvelope;
  } catch {
    payload = null;
  }
  const error = payload?.error;
  const fallback =
    response.status === 0
      ? 'The API could not be reached.'
      : response.status >= 500
        ? 'The server could not complete the request. Try again.'
        : `Request failed with status ${response.status}.`;
  return new ApiError({
    status: response.status,
    code: error?.code ?? `http_${response.status}`,
    message: error?.message || fallback,
    details: error?.details ?? {},
  });
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  query?: Record<string, QueryValue>;
  signal?: AbortSignal;
  timeoutMs?: number;
  /** Skip in-flight sharing (used for mutations and file uploads). */
  noDedupe?: boolean;
}

const inFlight = new Map<string, Promise<unknown>>();

async function performRequest<T>(path: string, options: RequestOptions): Promise<T> {
  const { method = 'GET', body, query, signal, timeoutMs = 20_000 } = options;
  const url = `${API_BASE_URL}${path}${buildQuery(query)}`;

  const controller = new AbortController();
  const timer = window.setTimeout(
    () => controller.abort(new DOMException('Timeout', 'TimeoutError')),
    timeoutMs,
  );
  const onAbort = () => controller.abort(signal?.reason);
  if (signal) {
    if (signal.aborted) controller.abort(signal.reason);
    else signal.addEventListener('abort', onAbort, { once: true });
  }

  const headers: Record<string, string> = { Accept: 'application/json' };
  let requestBody: BodyInit | undefined;

  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    requestBody = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: requestBody,
      signal: controller.signal,
    });
  } catch {
    if (controller.signal.aborted && !signal?.aborted) {
      throw new ApiError({
        status: 0,
        code: 'timeout',
        message: 'The request timed out. Check that the API is running and try again.',
      });
    }
    if (signal?.aborted) {
      throw new DOMException('Aborted', 'AbortError');
    }
    throw new ApiError({
      status: 0,
      code: 'network_error',
      message: 'The API could not be reached. Check that the backend is running.',
    });
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener('abort', onAbort);
  }

  if (response.status === 204) return undefined as T;

  if (!response.ok) {
    throw await parseError(response);
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (!contentType.includes('json')) {
    const text = await response.text();
    try {
      return JSON.parse(text) as T;
    } catch {
      throw new ApiError({
        status: response.status,
        code: 'invalid_response',
        message: 'The server returned an unexpected response.',
      });
    }
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError({
      status: response.status,
      code: 'invalid_response',
      message: 'The server returned an invalid JSON response.',
    });
  }
}

/** Typed JSON request with shared error handling. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = options.method ?? 'GET';
  const dedupe = method === 'GET' && !options.noDedupe && !options.signal;
  if (!dedupe) return performRequest<T>(path, options);

  const key = `${method} ${path}${buildQuery(options.query)}`;
  const existing = inFlight.get(key);
  if (existing) return existing as Promise<T>;

  const promise = performRequest<T>(path, options).finally(() => {
    inFlight.delete(key);
  });
  inFlight.set(key, promise);
  return promise;
}

export const api = {
  get: <T>(path: string, query?: Record<string, QueryValue>, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: 'GET', query, signal }),
  post: <T>(path: string, body?: unknown, query?: Record<string, QueryValue>) =>
    apiRequest<T>(path, { method: 'POST', body, query }),
  patch: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: 'PATCH', body }),
  delete: <T = void>(path: string, query?: Record<string, QueryValue>) =>
    apiRequest<T>(path, { method: 'DELETE', query }),
};

/** Upload a file as multipart/form-data. */
export function apiUpload<T>(path: string, file: File, query?: Record<string, QueryValue>): Promise<T> {
  const form = new FormData();
  form.append('file', file, file.name);
  return apiRequest<T>(path, { method: 'POST', body: form, query, timeoutMs: 60_000 });
}

/** GET a file and return it as a Blob (for CSV export). */
export async function apiDownload(path: string, query?: Record<string, QueryValue>): Promise<Blob> {
  const url = `${API_BASE_URL}${path}${buildQuery(query)}`;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 60_000);
  let response: Response;
  try {
    response = await fetch(url, { headers: { Accept: 'text/csv' }, signal: controller.signal });
  } catch {
    throw new ApiError({
      status: 0,
      code: 'network_error',
      message: 'The API could not be reached. Check that the backend is running.',
    });
  } finally {
    window.clearTimeout(timer);
  }
  if (!response.ok) throw await parseError(response);
  return response.blob();
}
