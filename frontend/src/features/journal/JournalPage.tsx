import { useState } from 'react';
import { Link } from 'react-router-dom';
import { NotebookPen, Plus, Trash2 } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ConfirmDialog } from '@/components/ui/confirm-dialog';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { useDeleteJournalEntry, useJournalEntries } from '@/hooks/useJournal';
import { formatDateTime } from '@/lib/dates';
import type { JournalEntryRead } from '@/types/api';

export function JournalPage() {
  const journal = useJournalEntries();
  const deleteEntry = useDeleteJournalEntry();
  const [pendingDelete, setPendingDelete] = useState<JournalEntryRead | null>(null);

  async function handleDelete() {
    if (!pendingDelete) return;
    try {
      await deleteEntry.mutateAsync(pendingDelete.entry_id);
      setPendingDelete(null);
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Journal"
        description="One reflection entry per trade: thesis, execution, emotions, discipline and lessons. Journal entries feed the rule-violation analytics."
        actions={
          <Button asChild>
            <Link to="/journal/new">
              <Plus className="h-4 w-4" aria-hidden="true" />
              New entry
            </Link>
          </Button>
        }
      />

      <Card>
        {journal.isError ? (
          <ErrorState error={journal.error} onRetry={() => void journal.refetch()} />
        ) : journal.isLoading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton key={index} className="h-10 w-full" />
            ))}
          </div>
        ) : (journal.data ?? []).length === 0 ? (
          <EmptyState
            icon={<NotebookPen className="h-5 w-5" aria-hidden="true" />}
            title="No journal entries yet"
            description="Write your first reflection to connect decisions with results."
            action={
              <Button asChild size="sm">
                <Link to="/journal/new">
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  New entry
                </Link>
              </Button>
            }
          />
        ) : (
          <TableWrap>
            <Table>
              <THead>
                <TR>
                  <TH>Entry</TH>
                  <TH>Discipline</TH>
                  <TH>Violations</TH>
                  <TH>Lessons learned</TH>
                  <TH>Updated</TH>
                  <TH>
                    <span className="sr-only">Actions</span>
                  </TH>
                </TR>
              </THead>
              <TBody>
                {(journal.data ?? []).map((entry) => (
                  <TR key={entry.entry_id} className="align-top hover:bg-hover/60">
                    <TD>
                      <Link
                        to={`/journal/${entry.entry_id}`}
                        className="font-medium text-primary hover:underline"
                      >
                        Open entry
                      </Link>
                      <div className="mt-0.5 text-[11px] text-muted-fg">
                        Trade {entry.trade_id.slice(0, 8)}…
                      </div>
                    </TD>
                    <TD>
                      {entry.discipline_score != null ? (
                        <Badge
                          variant={
                            entry.discipline_score >= 4
                              ? 'success'
                              : entry.discipline_score >= 3
                                ? 'warning'
                                : 'danger'
                          }
                        >
                          {entry.discipline_score}/5
                        </Badge>
                      ) : (
                        '—'
                      )}
                    </TD>
                    <TD>
                      {entry.rule_violations.length === 0 ? (
                        '—'
                      ) : (
                        <span className="flex max-w-48 flex-wrap gap-1">
                          {entry.rule_violations.slice(0, 2).map((violation) => (
                            <Badge key={violation} variant="danger">
                              {violation}
                            </Badge>
                          ))}
                          {entry.rule_violations.length > 2 ? (
                            <Badge variant="outline">+{entry.rule_violations.length - 2}</Badge>
                          ) : null}
                        </span>
                      )}
                    </TD>
                    <TD className="max-w-72">
                      <p className="line-clamp-2 whitespace-normal text-muted-fg">
                        {entry.lessons_learned || entry.pre_trade_thesis || '—'}
                      </p>
                    </TD>
                    <TD className="text-muted-fg">{formatDateTime(entry.updated_at)}</TD>
                    <TD>
                      <div className="flex items-center gap-1">
                        <Button asChild variant="secondary" size="sm">
                          <Link to={`/journal/${entry.entry_id}`}>View</Link>
                        </Button>
                        <Button asChild variant="ghost" size="sm">
                          <Link to={`/journal/${entry.entry_id}/edit`}>Edit</Link>
                        </Button>
                        <Button
                          variant="ghost"
                          size="iconSm"
                          onClick={() => setPendingDelete(entry)}
                          aria-label="Delete journal entry"
                        >
                          <Trash2 className="h-3.5 w-3.5 text-loss" aria-hidden="true" />
                        </Button>
                      </div>
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </TableWrap>
        )}
      </Card>

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        onOpenChange={(next) => {
          if (!next && !deleteEntry.isPending) setPendingDelete(null);
        }}
        title="Delete journal entry?"
        description="The reflection for this trade will be removed. The trade itself stays."
        confirmLabel="Delete entry"
        destructive
        loading={deleteEntry.isPending}
        onConfirm={() => void handleDelete()}
        body={
          <p className="text-sm text-muted-fg">
            This cannot be undone. Rule violations and discipline scores from this entry stop appearing in
            analytics.
          </p>
        }
      />
    </div>
  );
}
