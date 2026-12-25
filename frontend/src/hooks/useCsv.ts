import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { getErrorMessage } from '@/lib/errors';
import { afterCommit, invalidateTradingData } from '@/lib/query-keys';
import { csvService } from '@/services/csv';
import type { CsvImportResponse, DedupeStrategy } from '@/types/api';

export function useCsvPreview() {
  return useMutation({
    mutationFn: ({ file, accountId }: { file: File; accountId?: string }) =>
      csvService.preview(file, accountId),
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useCsvImport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      file,
      accountId,
      dedupe,
      skipInvalid,
    }: {
      file: File;
      accountId?: string;
      dedupe: DedupeStrategy;
      skipInvalid: boolean;
    }) => csvService.importFile(file, { accountId, dedupe, skipInvalid }),
    onSuccess: (result: CsvImportResponse) => {
      toast.success(
        `Import finished: ${result.imported} imported, ${result.skipped} skipped, ${result.replaced} replaced`,
      );
      afterCommit(() => void invalidateTradingData(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}
