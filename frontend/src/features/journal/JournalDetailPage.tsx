import { useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, Trash2 } from 'lucide-react';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ConfirmDialog } from '@/components/ui/confirm-dialog';
import { useDeleteJournalEntry, useJournalEntry } from '@/hooks/useJournal';
import { formatDateTime } from '@/lib/dates';

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h3 className="text-[11px] font-medium tracking-wide text-muted-fg uppercase">{title}</h3>
      <div className="mt-1 text-sm break-words whitespace-pre-wrap text-fg">{children}</div>
    </div>
  );
}

function TextBlock({ value }: { value: string | null }) {
  return value ? <>{value}</> : <span className="text-muted-fg">Not written.</span>;
}

export function JournalDetailPage() {
  const { entryId } = useParams<{ entryId: string }>();
  const navigate = useNavigate();
  const journal = useJournalEntry(entryId);
  const deleteEntry = useDeleteJournalEntry();
  const [deleteOpen, setDeleteOpen] = useState(false);

  if (journal.isLoading) return <PageLoader />;

  if (journal.isError || !journal.data) {
    return (
      <>
        <Link
          to="/journal"
          className="mb-2 inline-flex items-center gap-1 text-xs text-muted-fg hover:text-fg"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to journal
        </Link>
        <Card>
          <ErrorState error={journal.error} onRetry={() => void journal.refetch()} />
        </Card>
      </>
    );
  }

  const entry = journal.data;
  const isLink = Boolean(entry.screenshot_reference && /^https?:\/\//i.test(entry.screenshot_reference));

  async function handleDelete() {
    try {
      await deleteEntry.mutateAsync(entry.entry_id);
      setDeleteOpen(false);
      navigate('/journal');
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <Link
        to="/journal"
        className="inline-flex items-center gap-1 text-xs text-muted-fg transition-colors hover:text-fg"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to journal
      </Link>

      <PageHeader
        title="Journal entry"
        description={`Linked trade ${entry.trade_id} · Created ${formatDateTime(entry.created_at)} · Updated ${formatDateTime(entry.updated_at)}`}
        actions={
          <>
            <Button asChild variant="secondary">
              <Link to={`/trades/${entry.trade_id}`}>Open trade</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link to={`/journal/${entry.entry_id}/edit`}>
                <Pencil className="h-4 w-4" aria-hidden="true" />
                Edit
              </Link>
            </Button>
            <Button variant="dangerOutline" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Delete
            </Button>
          </>
        }
      />

      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
          <CardTitle>Summary</CardTitle>
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant={
                entry.discipline_score != null && entry.discipline_score >= 4
                  ? 'success'
                  : entry.discipline_score != null && entry.discipline_score >= 3
                    ? 'warning'
                    : 'danger'
              }
            >
              Discipline {entry.discipline_score != null ? `${entry.discipline_score}/5` : 'not rated'}
            </Badge>
            {entry.tags.map((tag) => (
              <Badge key={tag} variant="outline">
                {tag}
              </Badge>
            ))}
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <Section title="Pre-trade thesis">
            <TextBlock value={entry.pre_trade_thesis} />
          </Section>
          <Section title="Market context">
            <TextBlock value={entry.market_context} />
          </Section>
          <Section title="Entry rationale">
            <TextBlock value={entry.entry_rationale} />
          </Section>
          <Section title="Exit rationale">
            <TextBlock value={entry.exit_rationale} />
          </Section>
          <Section title="Emotions before">
            <TextBlock value={entry.emotions_before} />
          </Section>
          <Section title="Emotions during">
            <TextBlock value={entry.emotions_during} />
          </Section>
          <Section title="Rule violations">
            {entry.rule_violations.length === 0 ? (
              <span className="text-muted-fg">No rule violations recorded.</span>
            ) : (
              <span className="flex flex-wrap gap-1">
                {entry.rule_violations.map((violation) => (
                  <Badge key={violation} variant="danger">
                    {violation}
                  </Badge>
                ))}
              </span>
            )}
          </Section>
          <Section title="Screenshot reference">
            {entry.screenshot_reference ? (
              isLink ? (
                <a
                  href={entry.screenshot_reference}
                  target="_blank"
                  rel="noreferrer"
                  className="break-all text-primary hover:underline"
                >
                  {entry.screenshot_reference}
                </a>
              ) : (
                entry.screenshot_reference
              )
            ) : (
              <span className="text-muted-fg">None.</span>
            )}
          </Section>
          <Section title="Lessons learned">
            <TextBlock value={entry.lessons_learned} />
          </Section>
        </CardContent>
      </Card>

      <ConfirmDialog
        open={deleteOpen}
        onOpenChange={(next) => {
          if (!deleteEntry.isPending) setDeleteOpen(next);
        }}
        title="Delete journal entry?"
        description="The reflection for this trade will be removed. The trade itself stays."
        confirmLabel="Delete entry"
        destructive
        loading={deleteEntry.isPending}
        onConfirm={() => void handleDelete()}
        body={<p className="text-sm text-muted-fg">This cannot be undone.</p>}
      />
    </div>
  );
}
