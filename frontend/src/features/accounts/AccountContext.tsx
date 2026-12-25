import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { useAccounts } from '@/hooks/useAccounts';
import type { AccountRead } from '@/types/api';

const STORAGE_KEY = 'tj.account';

export interface AccountContextValue {
  accounts: AccountRead[];
  selectedAccountId: string | null;
  selectedAccount: AccountRead | null;
  selectAccount: (accountId: string | null) => void;
  isLoading: boolean;
  error: unknown;
}

const AccountContext = createContext<AccountContextValue | null>(null);

function readStoredAccount(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function AccountProvider({ children }: { children: ReactNode }) {
  const { data: accounts = [], isLoading, error } = useAccounts();
  const [storedAccountId, setSelectedAccountId] = useState<string | null>(readStoredAccount);
  // A selection made right after creating an account, before the accounts list
  // has refetched. It must not be treated as stale during that short window.
  const freshSelectionRef = useRef<string | null>(null);

  // Fall back to the first account during the same render in which accounts
  // arrive, so pages never flash the "no account selected" state.
  const selectedAccountId = useMemo<string | null>(() => {
    if (
      storedAccountId &&
      (accounts.some((account) => account.account_id === storedAccountId) ||
        freshSelectionRef.current === storedAccountId)
    ) {
      return storedAccountId;
    }
    return accounts[0]?.account_id ?? null;
  }, [accounts, storedAccountId]);

  // Keep the stored selection in sync with the resolved selection.
  useEffect(() => {
    if (isLoading) return;
    if (storedAccountId && accounts.some((account) => account.account_id === storedAccountId)) {
      freshSelectionRef.current = null;
    }
    if (selectedAccountId !== storedAccountId) setSelectedAccountId(selectedAccountId);
  }, [accounts, isLoading, selectedAccountId, storedAccountId]);

  useEffect(() => {
    try {
      if (selectedAccountId) window.localStorage.setItem(STORAGE_KEY, selectedAccountId);
      else window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Storage can be unavailable (private mode); selection still works in memory.
    }
  }, [selectedAccountId]);

  const selectAccount = useCallback((accountId: string | null) => {
    freshSelectionRef.current = accountId;
    setSelectedAccountId(accountId);
  }, []);

  const value = useMemo<AccountContextValue>(
    () => ({
      accounts,
      selectedAccountId,
      selectedAccount: accounts.find((account) => account.account_id === selectedAccountId) ?? null,
      selectAccount,
      isLoading,
      error,
    }),
    [accounts, selectedAccountId, selectAccount, isLoading, error],
  );

  return <AccountContext.Provider value={value}>{children}</AccountContext.Provider>;
}

export function useAccountContext(): AccountContextValue {
  const context = useContext(AccountContext);
  if (!context) throw new Error('useAccountContext must be used inside AccountProvider');
  return context;
}
