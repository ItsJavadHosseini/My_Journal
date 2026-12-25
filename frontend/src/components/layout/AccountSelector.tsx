import { Link } from 'react-router-dom';
import { Building2 } from 'lucide-react';
import { Select } from '@/components/ui/input';
import { useAccountContext } from '@/features/accounts/AccountContext';

export function AccountSelector() {
  const { accounts, selectedAccountId, selectAccount, isLoading } = useAccountContext();

  if (!isLoading && accounts.length === 0) {
    return (
      <Link
        to="/accounts"
        className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-dashed border-line-strong px-3 text-xs font-medium text-primary transition-colors hover:bg-primary-soft"
      >
        <Building2 className="h-4 w-4" aria-hidden="true" />
        Create account
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <Building2 className="hidden h-4 w-4 text-muted-fg sm:block" aria-hidden="true" />
      <Select
        aria-label="Active trading account"
        value={selectedAccountId ?? ''}
        disabled={isLoading || accounts.length === 0}
        onChange={(event) => selectAccount(event.target.value || null)}
        className="w-42 sm:w-52"
      >
        {accounts.length === 0 ? <option value="">Loading…</option> : null}
        {accounts.map((account) => (
          <option key={account.account_id} value={account.account_id}>
            {account.name}
            {account.currency ? ` · ${account.currency}` : ''}
          </option>
        ))}
      </Select>
    </div>
  );
}
