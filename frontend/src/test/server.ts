import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import type { AccountRead, AccountStatsRead, DrawdownReport, GroupStat, TradeRead } from '@/types/api';

export const mockAccount: AccountRead = {
  account_id: '11111111-1111-4111-8111-111111111111',
  name: 'Test Account',
  broker_or_prop_firm: 'Acme Brokers',
  platform: 'MT5',
  currency: 'USD',
  account_type: 'demo',
  status: 'active',
  evaluation_stage: null,
  initial_balance: '10000.00',
  initial_equity: '10000.00',
  daily_drawdown_limit: '500.00',
  maximum_drawdown_limit: '1000.00',
  profit_target: null,
  start_date: null,
  notes: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  balance: '11250.00',
  equity: '11250.00',
  realized_pnl: '1250.00',
};

export const mockStats: AccountStatsRead = {
  account_id: mockAccount.account_id,
  total_trades: 4,
  closed_trades: 3,
  open_trades: 1,
  planned_trades: 0,
  cancelled_trades: 0,
  trades_with_pnl: 3,
  winning_trades: 2,
  losing_trades: 1,
  breakeven_trades: 0,
  win_rate: '66.67',
  gross_profit: '1500.00',
  gross_loss: '-250.00',
  net_pnl: '1250.00',
  profit_factor: '6.00',
  expectancy: '416.67',
  total_commission: '0.00',
  total_swap: '0.00',
  total_other_fees: '0.00',
  largest_win: '1500.00',
  largest_loss: '-250.00',
  max_drawdown: '200.00',
  max_drawdown_percentage: '2.00',
  balance: '11250.00',
  equity: '11250.00',
  first_trade_at: '2026-01-02T10:00:00Z',
  last_trade_at: '2026-02-10T10:00:00Z',
};

export const mockTrade: TradeRead = {
  trade_id: '22222222-2222-4222-8222-222222222222',
  account_id: mockAccount.account_id,
  position_id: null,
  symbol: 'EURUSD',
  market: 'forex',
  direction: 'BUY',
  setup_name: 'Breakout',
  strategy_name: 'London open',
  timeframe: 'H1',
  session: 'London',
  plan_id: null,
  position_size: '1.00',
  contract_size: '100000',
  entry_time: '2026-02-10T08:00:00Z',
  entry_price: '1.08500',
  stop_loss: '1.08000',
  take_profit: '1.09500',
  exit_time: '2026-02-10T12:00:00Z',
  exit_price: '1.09000',
  status: 'closed',
  gross_pnl: '500.00',
  commission: '0.00',
  swap: '0.00',
  other_fees: '0.00',
  net_pnl: '500.00',
  initial_risk_amount: '100.00',
  risk_percentage: '1.00',
  planned_reward_risk_ratio: '2.00',
  realized_r_multiple: '5.00',
  execution_notes: null,
  created_at: '2026-02-10T08:01:00Z',
  updated_at: '2026-02-10T12:01:00Z',
  tags: [],
  has_journal_entry: false,
};

export const mockDrawdown: DrawdownReport = {
  account_id: mockAccount.account_id,
  starting_balance: '10000.00',
  max_drawdown: '200.00',
  max_drawdown_percentage: '2.00',
  max_drawdown_start: null,
  max_drawdown_end: null,
  current_drawdown: '0.00',
  current_drawdown_percentage: '0.00',
  largest_single_trade_loss: '-250.00',
  curve: [],
};

export const mockSymbolStat: GroupStat = {
  key: 'EURUSD',
  trades: 2,
  closed_trades: 2,
  winning_trades: 1,
  losing_trades: 1,
  breakeven_trades: 0,
  win_rate: '50.00',
  net_pnl: '1250.00',
  gross_profit: '1500.00',
  gross_loss: '-250.00',
  average_pnl: '625.00',
  profit_factor: '6.00',
  largest_win: '1500.00',
  largest_loss: '-250.00',
  total_realized_r: '1.50',
};

export const handlers = [
  http.get('*/health', () => HttpResponse.json({ status: 'ok', database: 'ok', version: '0.1.0' })),
  http.get('*/api/v1/accounts', () => HttpResponse.json([mockAccount])),
  http.get('*/api/v1/accounts/:accountId/stats', ({ request }) => {
    const url = new URL(request.url);
    // The previous window before the custom range 2026-03-01..2026-03-10 ends on 2026-02-28.
    if (url.searchParams.get('end_date') === '2026-02-28') {
      return HttpResponse.json({
        ...mockStats,
        total_trades: 2,
        net_pnl: '500.00',
        win_rate: '50.00',
        balance: '10500.00',
        equity: '10500.00',
        max_drawdown: '100.00',
      });
    }
    return HttpResponse.json(mockStats);
  }),
  http.get('*/api/v1/accounts/:accountId/equity-curve', () =>
    HttpResponse.json({
      account_id: mockAccount.account_id,
      source: 'realized',
      starting_balance: '10000.00',
      points: [],
    }),
  ),
  http.get('*/api/v1/analytics/drawdown', () => HttpResponse.json(mockDrawdown)),
  http.get('*/api/v1/analytics/by-symbol', () => HttpResponse.json([mockSymbolStat])),
  http.get('*/api/v1/analytics/by-direction', () => HttpResponse.json([])),
  http.get('*/api/v1/trades', () =>
    HttpResponse.json({ items: [mockTrade], total: 1, page: 1, page_size: 5, pages: 1 }),
  ),
  http.get('*/api/v1/tags', () => HttpResponse.json([])),
];

export const server = setupServer(...handlers);
