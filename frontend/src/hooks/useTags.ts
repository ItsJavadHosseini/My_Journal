import { useQuery } from '@tanstack/react-query';
import { queryKeys } from '@/lib/query-keys';
import { tagsService } from '@/services/tags';

export function useTags(kind?: string) {
  return useQuery({
    queryKey: queryKeys.tags(kind),
    queryFn: ({ signal }) => tagsService.list(kind, signal),
  });
}
