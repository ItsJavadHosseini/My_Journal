import { apiDownload, apiUpload } from '@/lib/api-client';
import type { DedupeStrategy, CsvImportResponse, CsvPreviewResponse } from '@/types/api';

export const csvService = {
  preview: (file: File, accountId?: string) =>
    apiUpload<CsvPreviewResponse>('/trades/import/preview', file, {
      account_id: accountId || undefined,
    }),
  importFile: (file: File, options: { accountId?: string; dedupe: DedupeStrategy; skipInvalid: boolean }) =>
    apiUpload<CsvImportResponse>('/trades/import', file, {
      account_id: options.accountId || undefined,
      dedupe_strategy: options.dedupe,
      skip_invalid: options.skipInvalid || undefined,
    }),
  exportTrades: (params: { accountId?: string; startDate?: string; endDate?: string }) =>
    apiDownload('/trades/export', {
      account_id: params.accountId || undefined,
      start_date: params.startDate || undefined,
      end_date: params.endDate || undefined,
    }),
};
