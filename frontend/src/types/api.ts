/**
 * API types are generated from the backend's OpenAPI document
 * (see `npm run generate:api`). This file gives them short names.
 */
import type { components } from './openapi';

type Schemas = components['schemas'];

export type AccountType = 'personal' | 'demo' | 'prop';
export type AccountStatus = 'active' | 'paused' | 'passed' | 'breached' | 'closed';
export type TradeDirection = 'BUY' | 'SELL';
export type TradeStatus = 'planned' | 'open' | 'closed' | 'cancelled';
export type TagKind = 'setup' | 'strategy' | 'session' | 'market_condition' | 'mistake' | 'custom';
export type EquitySource = 'realized' | 'snapshots';
export type DedupeStrategy = 'skip' | 'replace' | 'error';
export type GroupField = 'symbol' | 'strategy' | 'setup' | 'session' | 'direction' | 'weekday';

export type AccountRead = Schemas['AccountRead'];
export type AccountCreate = Schemas['AccountCreate'];
export type AccountUpdate = Schemas['AccountUpdate'];
export type AccountStatsRead = Schemas['AccountStatsRead'];
export type BalanceSnapshotCreate = Schemas['BalanceSnapshotCreate'];
export type BalanceSnapshotRead = Schemas['BalanceSnapshotRead'];
export type EquityCurveRead = Schemas['EquityCurveRead'];
export type EquityCurvePoint = Schemas['EquityCurvePoint'];

export type TradeRead = Schemas['TradeRead'];
export type TradeCreate = Schemas['TradeCreate'];
export type TradeUpdate = Schemas['TradeUpdate'];
export type TradeClose = Schemas['TradeClose'];
export type TradePage = Schemas['Page_TradeRead_'];

export type AnalyticsOverview = Schemas['AnalyticsOverview'];
export type PnLSummary = Schemas['PnLSummary'];
export type PeriodPnL = Schemas['PeriodPnL'];
export type GroupStat = Schemas['GroupStat'];
export type DrawdownReport = Schemas['DrawdownReport'];
export type DrawdownPoint = Schemas['DrawdownPoint'];
export type RiskMetric = Schemas['RiskMetric'];
export type RuleViolationReport = Schemas['RuleViolationReport'];
export type RuleViolationStat = Schemas['RuleViolationStat'];

export type RiskCheckRequest = Schemas['RiskCheckRequest'];
export type RiskCheckResponse = Schemas['RiskCheckResponse'];
export type RiskIssue = Schemas['RiskIssue'];

export type CsvPreviewResponse = Schemas['CsvPreviewResponse'];
export type CsvImportResponse = Schemas['CsvImportResponse'];
export type CsvRowError = Schemas['CsvRowError'];
export type CsvDuplicateRow = Schemas['CsvDuplicateRow'];

export type TradingPlanRead = Schemas['TradingPlanRead'];
export type TradingPlanCreate = Schemas['TradingPlanCreate'];
export type TradingPlanUpdate = Schemas['TradingPlanUpdate'];

export type JournalEntryRead = Schemas['JournalEntryRead'];
export type JournalEntryCreate = Schemas['JournalEntryCreate'];
export type JournalEntryUpdate = Schemas['JournalEntryUpdate'];

export type TagRead = Schemas['TagRead'];

export interface HealthStatus {
  status: string;
  database: string;
  version: string;
}

/** Validation error details as stored inside ApiError.details. */
export interface ValidationErrorDetail {
  loc: string[];
  message: string;
  type?: string;
}

export const TRADE_STATUSES: TradeStatus[] = ['planned', 'open', 'closed', 'cancelled'];
export const TRADE_DIRECTIONS: TradeDirection[] = ['BUY', 'SELL'];
export const ACCOUNT_TYPES: AccountType[] = ['personal', 'demo', 'prop'];
export const ACCOUNT_STATUSES: AccountStatus[] = ['active', 'paused', 'passed', 'breached', 'closed'];
export const TAG_KINDS: TagKind[] = ['setup', 'strategy', 'session', 'market_condition', 'mistake', 'custom'];
