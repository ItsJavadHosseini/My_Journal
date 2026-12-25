import { useState } from 'react';
import { Info, Tags } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';
import { Select } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { useTags } from '@/hooks/useTags';
import { formatDateTime } from '@/lib/dates';
import { TAG_KINDS } from '@/types/api';

function kindLabel(kind: string): string {
  return kind
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

export function TagsPage() {
  const [kind, setKind] = useState('');
  const tags = useTags(kind || undefined);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Tags"
        description="Tags label trades and journal entries by setup, strategy, session, market condition or mistake."
      />

      <div className="flex items-start gap-2 rounded-lg border border-primary/20 bg-primary-soft px-3 py-2.5 text-xs text-fg">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
        <p>
          Tags are read-only here because the API has no endpoint to create, rename or delete a tag. To add a
          tag, type its name in the Tags field of a trade. New names are saved automatically as{' '}
          <span className="font-medium">custom</span> tags. Journal entry tags are stored on the entry only
          and are not listed here.
        </p>
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
          <p className="text-xs text-muted-fg" aria-live="polite">
            {tags.data ? `${tags.data.length} tag${tags.data.length === 1 ? '' : 's'}` : ''}
          </p>
          <div className="flex items-center gap-2">
            <label htmlFor="tags-kind" className="text-xs text-muted-fg">
              Kind
            </label>
            <Select
              id="tags-kind"
              value={kind}
              onChange={(event) => setKind(event.target.value)}
              className="w-44"
            >
              <option value="">All kinds</option>
              {TAG_KINDS.map((item) => (
                <option key={item} value={item}>
                  {kindLabel(item)}
                </option>
              ))}
            </Select>
          </div>
        </div>
        <CardContent className="px-0 pb-0">
          {tags.isError ? (
            <ErrorState error={tags.error} onRetry={() => void tags.refetch()} />
          ) : tags.isLoading ? (
            <div className="space-y-2 p-4">
              {Array.from({ length: 5 }, (_, index) => (
                <Skeleton key={index} className="h-8 w-full" />
              ))}
            </div>
          ) : (tags.data ?? []).length === 0 ? (
            <EmptyState
              icon={<Tags className="h-5 w-5" aria-hidden="true" />}
              title="No tags found"
              description="Add tags to a trade or journal entry; they will appear here with their usage count."
            />
          ) : (
            <TableWrap>
              <Table>
                <THead>
                  <TR>
                    <TH>Name</TH>
                    <TH>Kind</TH>
                    <TH>Trades</TH>
                    <TH>Created</TH>
                  </TR>
                </THead>
                <TBody>
                  {(tags.data ?? []).map((tag) => (
                    <TR key={tag.tag_id} className="hover:bg-hover/60">
                      <TD className="font-medium text-fg">{tag.name}</TD>
                      <TD>
                        <Badge variant={tag.kind === 'custom' ? 'outline' : 'primary'}>
                          {kindLabel(tag.kind)}
                        </Badge>
                      </TD>
                      <TD className="tabular-nums">{tag.trade_count}</TD>
                      <TD className="text-muted-fg">{formatDateTime(tag.created_at)}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </TableWrap>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
