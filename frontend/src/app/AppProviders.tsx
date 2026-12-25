import { useState, type ReactNode } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'sonner';
import { createQueryClient } from '@/lib/query-client';
import { ThemeProvider, useTheme } from '@/app/ThemeProvider';
import { AccountProvider } from '@/features/accounts/AccountContext';

function AppToaster() {
  const { resolvedTheme } = useTheme();
  return <Toaster theme={resolvedTheme} position="top-right" closeButton toastOptions={{ duration: 4000 }} />;
}

export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient);

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AccountProvider>
          {children}
          <AppToaster />
        </AccountProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
