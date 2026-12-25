import { api } from '@/lib/api-client';
import type { TagRead } from '@/types/api';

export const tagsService = {
  list: (kind?: string, signal?: AbortSignal) => api.get<TagRead[]>('/tags', { kind }, signal),
};
