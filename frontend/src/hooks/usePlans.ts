import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { getErrorMessage } from '@/lib/errors';
import { afterCommit, queryKeys } from '@/lib/query-keys';
import { plansService } from '@/services/plans';
import type { TradingPlanCreate, TradingPlanUpdate } from '@/types/api';

export function usePlans(activeOnly = false) {
  return useQuery({
    queryKey: queryKeys.plans(activeOnly),
    queryFn: ({ signal }) => plansService.list(activeOnly, signal),
  });
}

function invalidatePlans(queryClient: ReturnType<typeof useQueryClient>): void {
  void queryClient.invalidateQueries({ queryKey: ['plans'] });
  void queryClient.invalidateQueries({ queryKey: ['trades'] });
}

export function useCreatePlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: TradingPlanCreate) => plansService.create(payload),
    onSuccess: (plan) => {
      toast.success(`Plan "${plan.name}" created`);
      afterCommit(() => invalidatePlans(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useUpdatePlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ planId, payload }: { planId: string; payload: TradingPlanUpdate }) =>
      plansService.update(planId, payload),
    onSuccess: (plan) => {
      toast.success(`Plan "${plan.name}" updated`);
      afterCommit(() => invalidatePlans(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useDeletePlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (planId: string) => plansService.remove(planId),
    onSuccess: () => {
      toast.success('Plan deleted');
      afterCommit(() => invalidatePlans(queryClient));
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}
