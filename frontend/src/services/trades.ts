import { api } from '@/lib/api-client';
import type { TradeCreate, TradeClose, TradePage, TradeRead, TradeUpdate } from '@/types/api';

export interface TradeListParams {
  account_id?: string;
  symbol?: string;
  direction?: string;
  status?: string;
  strategy_name?: string;
  setup_name?: string;
  session?: string;
  market?: string;
  plan_id?: string;
  tag?: string;
  start_date?: string;
  end_date?: string;
  profitable?: boolean;
  rule_violation?: boolean;
  min_net_pnl?: string;
  max_net_pnl?: string;
  page?: number;
  page_size?: number;
}

type Query = Record<string, string | number | boolean | null | undefined>;

export const tradesService = {
  list: (params: TradeListParams, signal?: AbortSignal) =>
    api.get<TradePage>('/trades', params as Query, signal),
  get: (tradeId: string, signal?: AbortSignal) => api.get<TradeRead>(`/trades/${tradeId}`, undefined, signal),
  create: (payload: TradeCreate) => api.post<TradeRead>('/trades', payload),
  update: (tradeId: string, payload: TradeUpdate) => api.patch<TradeRead>(`/trades/${tradeId}`, payload),
  close: (tradeId: string, payload: TradeClose) => api.post<TradeRead>(`/trades/${tradeId}/close`, payload),
  cancel: (tradeId: string, reason?: string) =>
    api.post<TradeRead>(`/trades/${tradeId}/cancel`, undefined, { reason }),
  remove: (tradeId: string, force: boolean) =>
    api.delete(`/trades/${tradeId}`, { force: force ? true : undefined }),
};
