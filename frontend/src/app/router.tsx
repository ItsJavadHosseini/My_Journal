import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import { DashboardPage } from '@/features/dashboard/DashboardPage';
import { TradesPage } from '@/features/trades/TradesPage';
import { TradeDetailPage } from '@/features/trades/TradeDetailPage';
import { TradeFormPage } from '@/features/trades/TradeFormPage';
import { AccountsPage } from '@/features/accounts/AccountsPage';
import { AnalyticsPage } from '@/features/analytics/AnalyticsPage';
import { JournalPage } from '@/features/journal/JournalPage';
import { JournalDetailPage } from '@/features/journal/JournalDetailPage';
import { JournalEditorPage } from '@/features/journal/JournalEditorPage';
import { PlansPage } from '@/features/plans/PlansPage';
import { RiskCheckPage } from '@/features/risk/RiskCheckPage';
import { TagsPage } from '@/features/tags/TagsPage';
import { DataPage } from '@/features/data/DataPage';
import { SettingsPage } from '@/features/settings/SettingsPage';
import { NotFoundPage } from '@/features/not-found/NotFoundPage';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'trades', element: <TradesPage /> },
      { path: 'trades/new', element: <TradeFormPage mode="create" /> },
      { path: 'trades/:tradeId', element: <TradeDetailPage /> },
      { path: 'trades/:tradeId/edit', element: <TradeFormPage mode="edit" /> },
      { path: 'accounts', element: <AccountsPage /> },
      { path: 'analytics', element: <AnalyticsPage /> },
      { path: 'journal', element: <JournalPage /> },
      { path: 'journal/new', element: <JournalEditorPage mode="create" /> },
      { path: 'journal/:entryId', element: <JournalDetailPage /> },
      { path: 'journal/:entryId/edit', element: <JournalEditorPage mode="edit" /> },
      { path: 'trading-plans', element: <PlansPage /> },
      { path: 'risk', element: <RiskCheckPage /> },
      { path: 'tags', element: <TagsPage /> },
      { path: 'data', element: <DataPage /> },
      { path: 'settings', element: <SettingsPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);
