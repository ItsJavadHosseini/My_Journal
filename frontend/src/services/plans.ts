import { api } from '@/lib/api-client';
import type { TradingPlanCreate, TradingPlanRead, TradingPlanUpdate } from '@/types/api';

export const plansService = {
  list: (activeOnly = false, signal?: AbortSignal) =>
    api.get<TradingPlanRead[]>('/trading-plans', { active_only: activeOnly || undefined }, signal),
  get: (planId: string, signal?: AbortSignal) =>
    api.get<TradingPlanRead>(`/trading-plans/${planId}`, undefined, signal),
  create: (payload: TradingPlanCreate) => api.post<TradingPlanRead>('/trading-plans', payload),
  update: (planId: string, payload: TradingPlanUpdate) =>
    api.patch<TradingPlanRead>(`/trading-plans/${planId}`, payload),
  remove: (planId: string) => api.delete(`/trading-plans/${planId}`),
};
