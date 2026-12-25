import { Link } from 'react-router-dom';
import { Building2, CheckCircle2, Monitor, Moon, PanelsTopLeft, RefreshCw, Sun, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { PageHeader } from '@/components/common/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select } from '@/components/ui/input';
import { useTheme, type Theme } from '@/app/ThemeProvider';
import { useAccountContext } from '@/features/accounts/AccountContext';
import { useHealth } from '@/hooks/useHealth';
import { HEALTH_URL } from '@/services/health';

export function SettingsPage() {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const { accounts, selectedAccountId, selectAccount, selectedAccount } = useAccountContext();
  const health = useHealth();

  const online = Boolean(health.data) && !health.isError;

  function resetLayout() {
    try {
      window.localStorage.removeItem('tj.sidebar');
      toast.success('Sidebar layout reset. Reload the page to see it.');
    } catch {
      toast.error('Could not access browser storage.');
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <PageHeader
        title="Settings"
        description="These preferences are stored in this browser only. They are not sent to the server."
      />

      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
          <CardDescription>Light, dark or follow your operating system.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            {resolvedTheme === 'dark' ? (
              <Moon className="h-4 w-4 text-muted-fg" aria-hidden="true" />
            ) : (
              <Sun className="h-4 w-4 text-muted-fg" aria-hidden="true" />
            )}
            <label htmlFor="settings-theme" className="text-xs font-medium text-fg">
              Theme
            </label>
          </div>
          <Select
            id="settings-theme"
            value={theme}
            onChange={(event) => setTheme(event.target.value as Theme)}
            className="w-44"
          >
            <option value="light">Light</option>
            <option value="dark">Dark</option>
            <option value="system">System</option>
          </Select>
          <span className="inline-flex items-center gap-1 text-xs text-muted-fg">
            <Monitor className="h-3 w-3" aria-hidden="true" />
            Current: {resolvedTheme}
          </span>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Active account</CardTitle>
          <CardDescription>
            The account selector in the header uses the same selection. Dashboard, Trades, Analytics, Risk
            Check and Import / Export all work on this account.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3">
          <Building2 className="h-4 w-4 text-muted-fg" aria-hidden="true" />
          {accounts.length === 0 ? (
            <>
              <span className="text-sm text-muted-fg">No accounts yet.</span>
              <Button asChild variant="secondary" size="sm">
                <Link to="/accounts">Create an account</Link>
              </Button>
            </>
          ) : (
            <>
              <Select
                aria-label="Active trading account"
                value={selectedAccountId ?? ''}
                onChange={(event) => selectAccount(event.target.value || null)}
                className="w-64"
              >
                {accounts.map((account) => (
                  <option key={account.account_id} value={account.account_id}>
                    {account.name}
                    {account.currency ? ` · ${account.currency}` : ''}
                  </option>
                ))}
              </Select>
              {selectedAccount ? <Badge variant="primary">{selectedAccount.account_type}</Badge> : null}
              <Button asChild variant="ghost" size="sm">
                <Link to="/accounts">Manage accounts</Link>
              </Button>
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>API connection</CardTitle>
          <CardDescription>
            The frontend reads the backend health endpoint at <span className="font-mono">{HEALTH_URL}</span>.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            {online ? (
              <Badge variant="success" className="gap-1">
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                Connected
              </Badge>
            ) : health.isLoading ? (
              <Badge variant="neutral">Checking…</Badge>
            ) : (
              <Badge variant="danger" className="gap-1">
                <XCircle className="h-3 w-3" aria-hidden="true" />
                Offline
              </Badge>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void health.refetch()}
              loading={health.isFetching}
            >
              {!health.isFetching ? <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> : null}
              Check now
            </Button>
          </div>
          <dl className="grid grid-cols-3 gap-3 text-xs">
            <div>
              <dt className="text-muted-fg">API status</dt>
              <dd className="mt-0.5 font-medium text-fg">{health.data?.status ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-muted-fg">Database</dt>
              <dd className="mt-0.5 font-medium text-fg">{health.data?.database ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-muted-fg">Version</dt>
              <dd className="mt-0.5 font-medium text-fg">{health.data?.version ?? '—'}</dd>
            </div>
          </dl>
          {health.isError ? (
            <p className="text-xs text-loss" role="alert">
              The health check failed. Check that the backend is running.
            </p>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Layout</CardTitle>
          <CardDescription>The sidebar collapse state is saved in this browser.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="secondary" size="sm" onClick={resetLayout}>
            <PanelsTopLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Reset sidebar layout
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>About</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-xs text-muted-fg">
          <p>
            Trading Journal frontend, version 0.1.0. It talks to the FastAPI backend under{' '}
            <span className="font-mono">/api/v1</span>.
          </p>
          <p>The backend has no authentication. Run it on your own machine or a trusted network only.</p>
          <p>
            <a
              href="/docs"
              target="_blank"
              rel="noreferrer"
              className="font-medium text-primary hover:underline"
            >
              Open API docs
            </a>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
