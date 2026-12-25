import { useHealth } from '@/hooks/useHealth';
import { cn } from '@/lib/cn';

/** Small live indicator for the backend health endpoint (polled every 30s). */
export function HealthIndicator() {
  const { data, isError, isLoading } = useHealth();
  const online = Boolean(data) && !isError;

  const label = isLoading ? 'Checking API' : online ? 'API connected' : 'API offline';
  const title = online
    ? `Backend ${data?.status ?? 'ok'} · database ${data?.database ?? 'ok'} · v${data?.version ?? '?'}`
    : 'The backend health check failed. Check that the API is running.';

  return (
    <span
      className="inline-flex items-center gap-1.5 text-xs text-muted-fg"
      title={title}
      role="status"
      aria-live="polite"
    >
      <span
        className={cn(
          'h-2 w-2 rounded-full',
          isLoading ? 'animate-pulse bg-muted-fg' : online ? 'bg-profit' : 'bg-loss',
        )}
        aria-hidden="true"
      />
      <span className="hidden md:inline">{label}</span>
      <span className="sr-only">API status: {label}</span>
    </span>
  );
}
