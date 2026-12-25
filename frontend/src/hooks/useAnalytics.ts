import { keepPreviousData, useQuery } from '@tanstack/react-query';
import type { DateScope } from '@/lib/query-keys';
import { queryKeys } from '@/lib/query-keys';
import { analyticsService } from '@/services/analytics';
import type { GroupField } from '@/types/api';

function enabled(accountId: string | null): accountId is string {
  return Boolean(accountId);
}

export function useAnalyticsOverview(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('overview', accountId ?? '', scope),
    queryFn: ({ signal }) => analyticsService.overview({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function usePnlSummary(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('pnl', accountId ?? '', scope),
    queryFn: ({ signal }) => analyticsService.pnl({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function useDailyPnl(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('daily', accountId ?? '', scope),
    queryFn: ({ signal }) => analyticsService.daily({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function useMonthlyPnl(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('monthly', accountId ?? '', scope),
    queryFn: ({ signal }) => analyticsService.monthly({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function useGroupedPerformance(field: GroupField, accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart(`by-${field}`, accountId ?? '', scope),
    queryFn: ({ signal }) =>
      analyticsService.grouped(field, { account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function useDrawdown(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('drawdown', accountId ?? '', scope),
    queryFn: ({ signal }) => analyticsService.drawdown({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function useRiskMetrics(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('risk', accountId ?? '', scope),
    queryFn: ({ signal }) => analyticsService.risk({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}

export function useRuleViolations(accountId: string | null, scope: DateScope) {
  return useQuery({
    queryKey: queryKeys.analyticsPart('rule-violations', accountId ?? '', scope),
    queryFn: ({ signal }) =>
      analyticsService.ruleViolations({ account_id: accountId as string, ...scope }, signal),
    enabled: enabled(accountId),
    placeholderData: keepPreviousData,
  });
}
