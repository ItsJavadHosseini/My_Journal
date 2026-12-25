import { useMutation } from '@tanstack/react-query';
import { riskService } from '@/services/risk';
import type { RiskCheckRequest, RiskCheckResponse } from '@/types/api';

export function useRiskCheck() {
  return useMutation<RiskCheckResponse, Error, RiskCheckRequest>({
    mutationFn: (payload) => riskService.check(payload),
  });
}
