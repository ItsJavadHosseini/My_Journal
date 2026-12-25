import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { JournalForm } from '@/features/journal/JournalForm';
import { Card } from '@/components/ui/card';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useJournalEntry } from '@/hooks/useJournal';
import { useTrades } from '@/hooks/useTrades';

export function JournalEditorPage({ mode }: { mode: 'create' | 'edit' }) {
  const { entryId } = useParams<{ entryId: string }>();
  const [searchParams] = useSearchParams();
  const presetTradeId = searchParams.get('tradeId') ?? '';
  const { selectedAccountId, isLoading: accountsLoading } = useAccountContext();
  const entryQuery = useJournalEntry(mode === 'edit' ? entryId : undefined);
  const trades = useTrades(
    { account_id: selectedAccountId ?? undefined, page: 1, page_size: 100 },
    mode === 'create' && Boolean(selectedAccountId),
  );

  if (mode === 'edit') {
    if (entryQuery.isLoading) return <PageLoader />;
    if (entryQuery.isError || !entryQuery.data) {
      return (
        <>
          <PageHeader title="Edit journal entry" />
          <Card>
            <ErrorState error={entryQuery.error} onRetry={() => void entryQuery.refetch()} />
          </Card>
        </>
      );
    }
    const entry = entryQuery.data;
    return (
      <div className="mx-auto max-w-4xl">
        <Link
          to={`/journal/${entry.entry_id}`}
          className="mb-2 inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to entry
        </Link>
        <PageHeader
          title="Edit journal entry"
          description="Update your reflection. Empty fields are cleared."
        />
        <JournalForm mode="edit" entry={entry} />
      </div>
    );
  }

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;

  return (
    <div className="mx-auto max-w-4xl">
      <Link
        to="/journal"
        className="mb-2 inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to journal
      </Link>
      <PageHeader
        title="New journal entry"
        description="Record your thesis, execution, emotions and lessons for one trade."
      />
      <JournalForm mode="create" presetTradeId={presetTradeId} trades={trades.data?.items ?? []} />
    </div>
  );
}
