import { api } from '@/lib/api-client';
import type { DateScope } from '@/lib/query-keys';
import type {
  AccountCreate,
  AccountRead,
  AccountStatsRead,
  AccountUpdate,
  BalanceSnapshotCreate,
  BalanceSnapshotRead,
  EquityCurveRead,
  EquitySource,
} from '@/types/api';

export const accountsService = {
  list: (signal?: AbortSignal) => api.get<AccountRead[]>('/accounts', undefined, signal),
  get: (accountId: string, signal?: AbortSignal) =>
    api.get<AccountRead>(`/accounts/${accountId}`, undefined, signal),
  create: (payload: AccountCreate) => api.post<AccountRead>('/accounts', payload),
  update: (accountId: string, payload: AccountUpdate) =>
    api.patch<AccountRead>(`/accounts/${accountId}`, payload),
  stats: (accountId: string, scope: DateScope, signal?: AbortSignal) =>
    api.get<AccountStatsRead>(
      `/accounts/${accountId}/stats`,
      { start_date: scope.start_date, end_date: scope.end_date },
      signal,
    ),
  equityCurve: (accountId: string, scope: DateScope & { source: EquitySource }, signal?: AbortSignal) =>
    api.get<EquityCurveRead>(
      `/accounts/${accountId}/equity-curve`,
      { start_date: scope.start_date, end_date: scope.end_date, source: scope.source },
      signal,
    ),
  listSnapshots: (accountId: string, signal?: AbortSignal) =>
    api.get<BalanceSnapshotRead[]>(`/accounts/${accountId}/snapshots`, undefined, signal),
  createSnapshot: (accountId: string, payload: BalanceSnapshotCreate) =>
    api.post<BalanceSnapshotRead>(`/accounts/${accountId}/snapshots`, payload),
};
