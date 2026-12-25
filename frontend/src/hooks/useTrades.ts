import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { ApiError } from '@/lib/api-client';
import { getErrorMessage } from '@/lib/errors';
import { afterCommit, invalidateTradingData, queryKeys } from '@/lib/query-keys';
import { tradesService, type TradeListParams } from '@/services/trades';
import type { TradeClose, TradeCreate, TradeUpdate } from '@/types/api';

export function useTrades(params: TradeListParams, enabled = true) {
  return useQuery({
    queryKey: queryKeys.trades(params as Record<string, unknown>),
    queryFn: ({ signal }) => tradesService.list(params, signal),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useRecentTrades(accountId: string | null, limit = 5) {
  return useQuery({
    queryKey: queryKeys.recentTrades(accountId ?? '', limit),
    queryFn: ({ signal }) =>
      tradesService.list({ account_id: accountId as string, page: 1, page_size: limit }, signal),
    enabled: Boolean(accountId),
  });
}

export function useTrade(tradeId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.trade(tradeId ?? ''),
    queryFn: ({ signal }) => tradesService.get(tradeId as string, signal),
    enabled: Boolean(tradeId),
    // The backend commits after sending the response, so a trade opened in the
    // first moments after creation can briefly return 404. Retry that case.
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 404 && failureCount < 3) return true;
      return failureCount < 1;
    },
    retryDelay: 250,
  });
}

export function useCreateTrade() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: TradeCreate) => tradesService.create(payload),
    onSuccess: (trade) => {
      toast.success(`Trade ${trade.symbol} created`);
      queryClient.setQueryData(queryKeys.trade(trade.trade_id), trade);
      afterCommit(() => void invalidateTradingData(queryClient, trade.trade_id));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useUpdateTrade(tradeId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: TradeUpdate) => tradesService.update(tradeId, payload),
    onSuccess: (trade) => {
      toast.success('Trade updated');
      queryClient.setQueryData(queryKeys.trade(trade.trade_id), trade);
      afterCommit(() => void invalidateTradingData(queryClient, trade.trade_id));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useCloseTrade(tradeId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: TradeClose) => tradesService.close(tradeId, payload),
    onSuccess: (trade) => {
      toast.success('Trade closed');
      queryClient.setQueryData(queryKeys.trade(trade.trade_id), trade);
      afterCommit(() => void invalidateTradingData(queryClient, trade.trade_id));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useCancelTrade(tradeId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reason?: string) => tradesService.cancel(tradeId, reason),
    onSuccess: (trade) => {
      toast.success('Trade cancelled');
      queryClient.setQueryData(queryKeys.trade(trade.trade_id), trade);
      afterCommit(() => void invalidateTradingData(queryClient, trade.trade_id));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useDeleteTrade() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ tradeId, force }: { tradeId: string; force: boolean }) =>
      tradesService.remove(tradeId, force),
    onSuccess: (_data, variables) => {
      toast.success('Trade deleted');
      afterCommit(() => {
        queryClient.removeQueries({ queryKey: queryKeys.trade(variables.tradeId) });
        void invalidateTradingData(queryClient);
      });
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}
