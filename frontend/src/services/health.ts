import { ApiError } from '@/lib/api-client';
import type { HealthStatus } from '@/types/api';

/**
 * The health endpoint lives at the server root (`/health`), not under the
 * `/api/v1` prefix, so it is fetched directly. In dev and preview, Vite proxies
 * `/health` to the backend; in production, nginx proxies it.
 */
export const HEALTH_URL = (import.meta.env.VITE_HEALTH_URL || '/health').replace(/\/+$/, '');

async function check(signal?: AbortSignal): Promise<HealthStatus> {
  let response: Response;
  try {
    response = await fetch(HEALTH_URL, { headers: { Accept: 'application/json' }, signal });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError({
      status: 0,
      code: 'network_error',
      message: 'The API could not be reached.',
    });
  }
  if (!response.ok) {
    throw new ApiError({
      status: response.status,
      code: `http_${response.status}`,
      message: 'The API health check failed.',
    });
  }
  return (await response.json()) as HealthStatus;
}

export const healthService = { check };
