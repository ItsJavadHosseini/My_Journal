import { api } from '@/lib/api-client';
import type { DateScope } from '@/lib/query-keys';
import type {
  AnalyticsOverview,
  DrawdownReport,
  GroupField,
  GroupStat,
  PeriodPnL,
  PnLSummary,
  RiskMetric,
  RuleViolationReport,
} from '@/types/api';

export interface AnalyticsScope extends DateScope {
  account_id: string;
}

export const analyticsService = {
  overview: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<AnalyticsOverview>('/analytics/overview', { ...scope }, signal),
  pnl: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<PnLSummary>('/analytics/pnl', { ...scope }, signal),
  daily: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<PeriodPnL[]>('/analytics/daily', { ...scope }, signal),
  monthly: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<PeriodPnL[]>('/analytics/monthly', { ...scope }, signal),
  grouped: (field: GroupField, scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<GroupStat[]>(`/analytics/by-${field}`, { ...scope }, signal),
  drawdown: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<DrawdownReport>('/analytics/drawdown', { ...scope }, signal),
  risk: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<RiskMetric>('/analytics/risk', { ...scope }, signal),
  ruleViolations: (scope: AnalyticsScope, signal?: AbortSignal) =>
    api.get<RuleViolationReport>('/analytics/rule-violations', { ...scope }, signal),
};
