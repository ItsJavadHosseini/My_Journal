import type { QueryClient } from '@tanstack/react-query';

export interface DateScope {
  start_date?: string;
  end_date?: string;
}

/**
 * The backend commits the database transaction after it sends the response.
 * Refetches that start in the same tick can therefore miss the new state, so
 * mutation hooks refetch after this short settle delay.
 */
export const COMMIT_SETTLE_MS = 250;

export function afterCommit(run: () => void): void {
  window.setTimeout(run, COMMIT_SETTLE_MS);
}

export const queryKeys = {
  health: ['health'] as const,
  accounts: ['accounts'] as const,
  account: (id: string) => ['accounts', id] as const,
  accountStats: (id: string, scope: DateScope) => ['accounts', id, 'stats', scope] as const,
  equityCurve: (id: string, scope: DateScope, source: string) =>
    ['accounts', id, 'equity-curve', source, scope] as const,
  snapshots: (id: string) => ['accounts', id, 'snapshots'] as const,

  trades: (filters: Record<string, unknown>) => ['trades', filters] as const,
  trade: (id: string) => ['trades', 'detail', id] as const,
  recentTrades: (accountId: string, limit: number) => ['trades', 'recent', accountId, limit] as const,

  analytics: (scope: Record<string, unknown>) => ['analytics', scope] as const,
  analyticsPart: (part: string, accountId: string, scope: DateScope) =>
    ['analytics', part, accountId, scope] as const,

  journal: ['journal'] as const,
  journalList: (tradeId?: string) => ['journal', 'list', tradeId ?? 'all'] as const,
  journalEntry: (id: string) => ['journal', 'detail', id] as const,

  plans: (activeOnly?: boolean) => ['plans', activeOnly ?? false] as const,
  plan: (id: string) => ['plans', 'detail', id] as const,

  tags: (kind?: string) => ['tags', kind ?? 'all'] as const,

  riskCheck: (payloadKey: string) => ['risk-check', payloadKey] as const,
};

/**
 * Invalidate every server-state slice a trade can affect: account balances,
 * analytics, tag usage counts and trade lists. When `keepTradeId` is given,
 * that trade's detail query is left alone because the mutation just stored the
 * fresh trade in the cache.
 */
export function invalidateTradingData(queryClient: QueryClient, keepTradeId?: string): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ['accounts'] }),
    queryClient.invalidateQueries({
      queryKey: ['trades'],
      predicate: (query) =>
        !(keepTradeId && query.queryKey[1] === 'detail' && query.queryKey[2] === keepTradeId),
    }),
    queryClient.invalidateQueries({ queryKey: ['analytics'] }),
    queryClient.invalidateQueries({ queryKey: ['tags'] }),
    queryClient.invalidateQueries({ queryKey: ['journal'] }),
  ]);
}

export function invalidateAccountData(queryClient: QueryClient): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ['accounts'] }),
    queryClient.invalidateQueries({ queryKey: ['analytics'] }),
  ]);
}
