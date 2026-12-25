import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { AccountRequired } from '@/components/common/AccountRequired';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { TradeForm } from '@/features/trades/TradeForm';
import { Card } from '@/components/ui/card';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useTrade } from '@/hooks/useTrades';

export function TradeFormPage({ mode }: { mode: 'create' | 'edit' }) {
  const { tradeId } = useParams<{ tradeId: string }>();
  const navigate = useNavigate();
  const { accounts, selectedAccountId, selectedAccount, isLoading: accountsLoading } = useAccountContext();
  const tradeQuery = useTrade(mode === 'edit' ? tradeId : undefined);

  if (mode === 'edit') {
    if (tradeQuery.isLoading || accountsLoading) return <PageLoader />;
    if (tradeQuery.isError || !tradeQuery.data) {
      return (
        <>
          <PageHeader title="Edit trade" />
          <Card>
            <ErrorState error={tradeQuery.error} onRetry={() => void tradeQuery.refetch()} />
          </Card>
        </>
      );
    }
    const trade = tradeQuery.data;
    const account = accounts.find((item) => item.account_id === trade.account_id);
    return (
      <div className="mx-auto max-w-5xl">
        <Link
          to={`/trades/${trade.trade_id}`}
          className="mb-2 inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to trade
        </Link>
        <PageHeader
          title={`Edit trade · ${trade.symbol}`}
          description="Changes are validated by the server. Derived values such as net P&L and realized R are recalculated when their inputs change."
        />
        <TradeForm
          mode="edit"
          trade={trade}
          accountId={trade.account_id}
          accountName={account?.name ?? trade.account_id}
          onDone={(saved) => navigate(`/trades/${saved.trade_id}`)}
        />
      </div>
    );
  }

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;

  if (!selectedAccountId || !selectedAccount) {
    return (
      <>
        <PageHeader title="New trade" />
        <AccountRequired message="Select or create an account before adding a trade." />
      </>
    );
  }

  return (
    <div className="mx-auto max-w-5xl">
      <Link
        to="/trades"
        className="mb-2 inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to trades
      </Link>
      <PageHeader
        title="New trade"
        description="Record a planned, open or closed trade for the selected account."
      />
      <TradeForm
        mode="create"
        accountId={selectedAccountId}
        accountName={selectedAccount.name}
        onDone={(saved) => navigate(`/trades/${saved.trade_id}`)}
      />
    </div>
  );
}
