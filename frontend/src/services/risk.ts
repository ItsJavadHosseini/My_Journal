import { api } from '@/lib/api-client';
import type { RiskCheckRequest, RiskCheckResponse } from '@/types/api';

export const riskService = {
  check: (payload: RiskCheckRequest) => api.post<RiskCheckResponse>('/risk/check', payload),
};
