import { api } from '@/lib/api-client';
import type { JournalEntryCreate, JournalEntryRead, JournalEntryUpdate } from '@/types/api';

export const journalService = {
  list: (tradeId?: string, signal?: AbortSignal) =>
    api.get<JournalEntryRead[]>('/journal', { trade_id: tradeId }, signal),
  get: (entryId: string, signal?: AbortSignal) =>
    api.get<JournalEntryRead>(`/journal/${entryId}`, undefined, signal),
  create: (payload: JournalEntryCreate) => api.post<JournalEntryRead>('/journal', payload),
  update: (entryId: string, payload: JournalEntryUpdate) =>
    api.patch<JournalEntryRead>(`/journal/${entryId}`, payload),
  remove: (entryId: string) => api.delete(`/journal/${entryId}`),
};
