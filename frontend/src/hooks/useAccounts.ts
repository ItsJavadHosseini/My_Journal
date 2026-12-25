import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { getErrorMessage } from '@/lib/errors';
import { afterCommit, invalidateAccountData, queryKeys, type DateScope } from '@/lib/query-keys';
import { accountsService } from '@/services/accounts';
import type {
  AccountCreate,
  AccountRead,
  AccountUpdate,
  BalanceSnapshotCreate,
  EquitySource,
} from '@/types/api';

export function useAccounts() {
  return useQuery({
    queryKey: queryKeys.accounts,
    queryFn: ({ signal }) => accountsService.list(signal),
  });
}

export function useAccountStats(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.accountStats(accountId ?? '', scope),
    queryFn: ({ signal }) => accountsService.stats(accountId as string, scope, signal),
    enabled: Boolean(accountId),
  });
}

export function useEquityCurve(accountId: string | null, scope: DateScope, source: EquitySource) {
  return useQuery({
    queryKey: queryKeys.equityCurve(accountId ?? '', scope, source),
    queryFn: ({ signal }) => accountsService.equityCurve(accountId as string, { ...scope, source }, signal),
    enabled: Boolean(accountId),
  });
}

export function useSnapshots(accountId: string | null) {
  return useQuery({
    queryKey: queryKeys.snapshots(accountId ?? ''),
    queryFn: ({ signal }) => accountsService.listSnapshots(accountId as string, signal),
    enabled: Boolean(accountId),
  });
}

export function useCreateAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: AccountCreate) => accountsService.create(payload),
    onSuccess: (created) => {
      toast.success(`Account "${created.name}" created`);
      // Show the new account at once; the refetch below then confirms the server state.
      queryClient.setQueryData<AccountRead[]>(queryKeys.accounts, (current) =>
        current ? [...current, created] : [created],
      );
      afterCommit(() => void invalidateAccountData(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useUpdateAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ accountId, payload }: { accountId: string; payload: AccountUpdate }) =>
      accountsService.update(accountId, payload),
    onSuccess: (updated) => {
      toast.success(`Account "${updated.name}" updated`);
      queryClient.setQueryData<AccountRead[]>(queryKeys.accounts, (current) =>
        current ? current.map((item) => (item.account_id === updated.account_id ? updated : item)) : current,
      );
      afterCommit(() => void invalidateAccountData(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useCreateSnapshot(accountId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: BalanceSnapshotCreate) =>
      accountsService.createSnapshot(accountId as string, payload),
    onSuccess: () => {
      toast.success('Balance snapshot recorded');
      afterCommit(() => {
        void queryClient.invalidateQueries({ queryKey: queryKeys.snapshots(accountId ?? '') });
        void invalidateAccountData(queryClient);
      });
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}
