import { useQuery } from '@tanstack/react-query';
import { queryKeys } from '@/lib/query-keys';
import { healthService } from '@/services/health';

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => healthService.check(signal),
    refetchInterval: 30_000,
    retry: false,
    staleTime: 15_000,
  });
}
