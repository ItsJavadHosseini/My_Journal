import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { getErrorMessage } from '@/lib/errors';
import { afterCommit, queryKeys } from '@/lib/query-keys';
import { journalService } from '@/services/journal';
import type { JournalEntryCreate, JournalEntryUpdate } from '@/types/api';

export function useJournalEntries(tradeId?: string) {
  return useQuery({
    queryKey: queryKeys.journalList(tradeId),
    queryFn: ({ signal }) => journalService.list(tradeId, signal),
  });
}

export function useJournalEntry(entryId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.journalEntry(entryId ?? ''),
    queryFn: ({ signal }) => journalService.get(entryId as string, signal),
    enabled: Boolean(entryId),
  });
}

function invalidateJournalData(queryClient: ReturnType<typeof useQueryClient>): void {
  void queryClient.invalidateQueries({ queryKey: queryKeys.journal });
  void queryClient.invalidateQueries({ queryKey: ['trades'] });
  void queryClient.invalidateQueries({ queryKey: ['analytics'] });
}

export function useCreateJournalEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: JournalEntryCreate) => journalService.create(payload),
    onSuccess: (entry) => {
      toast.success('Journal entry saved');
      queryClient.setQueryData(queryKeys.journalEntry(entry.entry_id), entry);
      afterCommit(() => invalidateJournalData(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useUpdateJournalEntry(entryId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: JournalEntryUpdate) => journalService.update(entryId, payload),
    onSuccess: (entry) => {
      toast.success('Journal entry updated');
      queryClient.setQueryData(queryKeys.journalEntry(entry.entry_id), entry);
      afterCommit(() => invalidateJournalData(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useDeleteJournalEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entryId: string) => journalService.remove(entryId),
    onSuccess: () => {
      toast.success('Journal entry deleted');
      afterCommit(() => invalidateJournalData(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}
