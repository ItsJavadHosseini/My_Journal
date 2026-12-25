import { Link } from 'react-router-dom';
import { Building2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { EmptyState } from '@/components/common/EmptyState';

export interface AccountRequiredProps {
  message?: string;
}

/** Shown on pages that need a selected account when none exists yet. */
export function AccountRequired({ message }: AccountRequiredProps) {
  return (
    <Card>
      <EmptyState
        icon={<Building2 className="h-5 w-5" aria-hidden="true" />}
        title="No trading account selected"
        description={
          message ??
          'Create a trading account first. Balances, analytics and trades are all scoped to an account.'
        }
        action={
          <Button asChild>
            <Link to="/accounts">Go to Accounts</Link>
          </Button>
        }
      />
    </Card>
  );
}
