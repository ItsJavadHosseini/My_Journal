import { useRef, useState } from 'react';
import { Clock, Download, FileSpreadsheet, FileUp, Upload } from 'lucide-react';
import { toast } from 'sonner';
import { AccountRequired } from '@/components/common/AccountRequired';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { PageHeader } from '@/components/common/PageHeader';
import { PageLoader } from '@/components/common/PageLoader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { FormField } from '@/components/ui/form-field';
import { Input, Select } from '@/components/ui/input';
import { Switch } from '@/components/ui/switch';
import { Table, TableWrap, TBody, TD, TH, THead, TR } from '@/components/ui/table';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useCsvImport, useCsvPreview } from '@/hooks/useCsv';
import { downloadBlob } from '@/lib/csv-download';
import { getErrorMessage } from '@/lib/errors';
import { csvService } from '@/services/csv';
import type { CsvImportResponse, CsvPreviewResponse, DedupeStrategy } from '@/types/api';

function toRows(trades: unknown): Array<Record<string, unknown>> {
  if (!Array.isArray(trades)) return [];
  return trades.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === 'object');
}

function cellText(value: unknown): string {
  if (value === null || value === undefined) return '';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

function StatBox({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-line bg-muted/40 px-3 py-2">
      <p className="text-[11px] text-muted-fg">{label}</p>
      <p className="mt-0.5 truncate text-sm font-semibold text-fg tabular-nums" title={String(value)}>
        {value}
      </p>
    </div>
  );
}

function PreviewTables({ preview }: { preview: CsvPreviewResponse }) {
  const rows = toRows(preview.trades);
  const columns = rows.length > 0 ? Object.keys(rows[0]).slice(0, 12) : [];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
        <StatBox label="Rows read" value={preview.rows_read} />
        <StatBox label="Valid rows" value={preview.valid_rows} />
        <StatBox label="Invalid rows" value={preview.invalid_rows} />
        <StatBox label="Duplicate rows" value={preview.duplicate_rows} />
        <StatBox label="File" value={preview.filename} />
      </div>

      {preview.errors.length > 0 ? (
        <div>
          <h3 className="mb-2 text-xs font-semibold text-fg">
            Row errors ({preview.errors.length}
            {preview.errors.length > 100 ? ', first 100 shown' : ''})
          </h3>
          <TableWrap className="rounded-lg border border-line">
            <Table>
              <THead>
                <TR>
                  <TH>Row</TH>
                  <TH>Column</TH>
                  <TH>Message</TH>
                </TR>
              </THead>
              <TBody>
                {preview.errors.slice(0, 100).map((item, index) => (
                  <TR key={`${item.row}-${item.column ?? ''}-${index}`}>
                    <TD className="tabular-nums">{item.row}</TD>
                    <TD>{item.column ?? '—'}</TD>
                    <TD className="whitespace-normal text-loss">{item.message}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </TableWrap>
        </div>
      ) : null}

      {preview.duplicates.length > 0 ? (
        <div>
          <h3 className="mb-2 text-xs font-semibold text-fg">Duplicates ({preview.duplicates.length})</h3>
          <TableWrap className="rounded-lg border border-line">
            <Table>
              <THead>
                <TR>
                  <TH>Row</TH>
                  <TH>Reason</TH>
                  <TH>Existing trade</TH>
                </TR>
              </THead>
              <TBody>
                {preview.duplicates.slice(0, 100).map((item, index) => (
                  <TR key={`${item.row}-${index}`}>
                    <TD className="tabular-nums">{item.row}</TD>
                    <TD className="whitespace-normal">{item.reason}</TD>
                    <TD className="font-mono text-[11px] text-muted-fg">{item.existing_trade_id ?? '—'}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </TableWrap>
        </div>
      ) : null}

      {rows.length > 0 ? (
        <div>
          <h3 className="mb-2 text-xs font-semibold text-fg">
            Valid rows preview ({Math.min(rows.length, 10)} of {rows.length})
          </h3>
          <TableWrap className="rounded-lg border border-line">
            <Table>
              <THead>
                <TR>
                  {columns.map((column) => (
                    <TH key={column}>{column}</TH>
                  ))}
                </TR>
              </THead>
              <TBody>
                {rows.slice(0, 10).map((row, index) => (
                  <TR key={index}>
                    {columns.map((column) => (
                      <TD key={column} className="max-w-48 truncate">
                        {cellText(row[column]) || '—'}
                      </TD>
                    ))}
                  </TR>
                ))}
              </TBody>
            </Table>
          </TableWrap>
        </div>
      ) : null}
    </div>
  );
}

function ImportPanel({ accountId, accountName }: { accountId: string; accountName: string }) {
  const preview = useCsvPreview();
  const importCsv = useCsvImport();
  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [dedupe, setDedupe] = useState<DedupeStrategy>('skip');
  const [skipInvalid, setSkipInvalid] = useState(false);
  const [result, setResult] = useState<CsvImportResponse | null>(null);

  function handleFileChange(selected: File | null) {
    setFile(selected);
    setFileError(null);
    setResult(null);
    preview.reset();
    if (fileInput.current) fileInput.current.value = selected ? fileInput.current.value : '';
  }

  async function runPreview() {
    if (!file) {
      setFileError('Choose a CSV file first.');
      return;
    }
    setFileError(null);
    setResult(null);
    try {
      await preview.mutateAsync({ file, accountId });
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  async function runImport() {
    if (!file) {
      setFileError('Choose a CSV file first.');
      return;
    }
    try {
      const response = await importCsv.mutateAsync({ file, accountId, dedupe, skipInvalid });
      setResult(response);
    } catch {
      // The mutation hook shows the error toast.
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>CSV import</CardTitle>
          <CardDescription>
            Preview validates the file without saving anything. Import writes the valid rows into the selected
            account.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <FormField
              label="CSV file"
              htmlFor="csv-file"
              required
              error={fileError ?? undefined}
              hint="UTF-8, comma separated. Required columns: symbol, direction, entry_time, entry_price, position_size."
            >
              <Input
                ref={fileInput}
                id="csv-file"
                type="file"
                accept=".csv,text/csv"
                onChange={(event) => handleFileChange(event.target.files?.[0] ?? null)}
              />
            </FormField>
            <div className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-fg">Target account</span>
              <div className="flex h-9 items-center rounded-lg border border-line bg-muted/50 px-3 text-sm text-fg">
                {accountName}
              </div>
              <p className="text-xs text-muted-fg">
                All rows go into this account. The account_id query value takes priority over an account_id
                column in the file.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" onClick={() => void runPreview()} loading={preview.isPending}>
              {!preview.isPending ? <FileSpreadsheet className="h-4 w-4" aria-hidden="true" /> : null}
              Preview
            </Button>
            <Button
              onClick={() => void runImport()}
              loading={importCsv.isPending}
              disabled={!preview.data || importCsv.isPending}
            >
              {!importCsv.isPending ? <Upload className="h-4 w-4" aria-hidden="true" /> : null}
              Import valid rows
            </Button>
            {!preview.data ? (
              <span className="text-xs text-muted-fg">
                Run a preview first. Import is enabled after a preview.
              </span>
            ) : null}
          </div>

          <div className="flex flex-wrap items-end gap-4 border-t border-line pt-4">
            <FormField label="Duplicate strategy" htmlFor="csv-dedupe" className="w-56">
              <Select
                id="csv-dedupe"
                value={dedupe}
                onChange={(event) => setDedupe(event.target.value as DedupeStrategy)}
              >
                <option value="skip">Skip duplicates</option>
                <option value="replace">Replace duplicates</option>
                <option value="error">Stop on duplicates</option>
              </Select>
            </FormField>
            <div className="flex items-center gap-2 pb-2">
              <Switch
                id="csv-skip-invalid"
                checked={skipInvalid}
                onCheckedChange={setSkipInvalid}
                aria-label="Skip invalid rows"
              />
              <label htmlFor="csv-skip-invalid" className="text-xs text-fg">
                Skip invalid rows (import valid rows only)
              </label>
            </div>
          </div>

          {preview.isError ? (
            <ErrorState compact error={preview.error} onRetry={() => void runPreview()} />
          ) : null}

          {result ? (
            <div
              role="status"
              className="rounded-lg border border-profit/30 bg-profit-soft px-3 py-2.5 text-sm text-fg"
            >
              <p className="font-semibold text-profit">Import finished</p>
              <p className="mt-1 text-xs text-muted-fg">
                {result.imported} imported · {result.skipped} skipped · {result.replaced} replaced ·{' '}
                {result.rows_read} rows read · {result.invalid_rows} invalid
              </p>
            </div>
          ) : null}
          {importCsv.isError ? <ErrorState compact error={importCsv.error} /> : null}
        </CardContent>
      </Card>

      {preview.data ? (
        <Card>
          <CardHeader>
            <CardTitle>Preview · {preview.data.filename}</CardTitle>
            <CardDescription>
              Preview only: nothing is saved until you select Import valid rows. Row numbers start at 1 for
              the first data row.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <PreviewTables preview={preview.data} />
          </CardContent>
        </Card>
      ) : (
        <Card>
          <EmptyState
            icon={<FileUp className="h-5 w-5" aria-hidden="true" />}
            title="No preview yet"
            description="Choose a CSV file and select Preview to validate rows, duplicates and errors before importing."
          />
        </Card>
      )}
    </div>
  );
}

function ExportPanel({ accountId, accountName }: { accountId: string; accountName: string }) {
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [exporting, setExporting] = useState(false);
  const dateInvalid = Boolean(startDate && endDate && startDate > endDate);

  async function handleExport() {
    setExporting(true);
    try {
      const blob = await csvService.exportTrades({
        accountId,
        startDate: startDate || undefined,
        endDate: endDate || undefined,
      });
      downloadBlob(blob, 'trades.csv');
      toast.success('Export downloaded: trades.csv');
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setExporting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>CSV export</CardTitle>
        <CardDescription>
          Download trades of {accountName} as a UTF-8 CSV file named trades.csv. Leave the dates empty to
          export all trades.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-lg">
          <FormField label="From date" htmlFor="export-start">
            <Input
              id="export-start"
              type="date"
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
            />
          </FormField>
          <FormField label="To date" htmlFor="export-end">
            <Input
              id="export-end"
              type="date"
              value={endDate}
              onChange={(event) => setEndDate(event.target.value)}
            />
          </FormField>
        </div>
        {dateInvalid ? (
          <p className="text-xs text-loss" role="alert">
            The end date must be on or after the start date.
          </p>
        ) : null}
        <Button onClick={() => void handleExport()} loading={exporting} disabled={exporting || dateInvalid}>
          {!exporting ? <Download className="h-4 w-4" aria-hidden="true" /> : null}
          Download trades.csv
        </Button>
      </CardContent>
    </Card>
  );
}

function Mt5Panel() {
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>MT5 statement import</CardTitle>
          <CardDescription>HTML and XLSX account statements from MetaTrader 5.</CardDescription>
        </div>
        <Badge variant="warning" className="gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          Coming Soon
        </Badge>
      </CardHeader>
      <CardContent>
        <EmptyState
          icon={<Clock className="h-5 w-5" aria-hidden="true" />}
          title="MT5 import is not available yet"
          description="The backend has no HTTP endpoint or database storage for MT5 HTML/XLSX statements yet. Until it is added, use CSV import."
        />
      </CardContent>
    </Card>
  );
}

export function DataPage() {
  const { selectedAccountId, selectedAccount, isLoading: accountsLoading } = useAccountContext();

  if (accountsLoading) return <PageLoader label="Loading accounts…" />;
  if (!selectedAccountId || !selectedAccount) {
    return (
      <>
        <PageHeader title="Import / Export" />
        <AccountRequired message="Select or create an account before importing or exporting trades." />
      </>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Import / Export"
        description="Bring trades in from CSV, export your trades, and see the status of MT5 statement import."
      />

      <Tabs defaultValue="import">
        <TabsList>
          <TabsTrigger value="import">Import CSV</TabsTrigger>
          <TabsTrigger value="export">Export CSV</TabsTrigger>
          <TabsTrigger value="mt5">MT5 import</TabsTrigger>
        </TabsList>
        <TabsContent value="import">
          <ImportPanel accountId={selectedAccountId} accountName={selectedAccount.name} />
        </TabsContent>
        <TabsContent value="export">
          <ExportPanel accountId={selectedAccountId} accountName={selectedAccount.name} />
        </TabsContent>
        <TabsContent value="mt5">
          <Mt5Panel />
        </TabsContent>
      </Tabs>
    </div>
  );
}
