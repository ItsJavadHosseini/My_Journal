import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
}

/** Last line of defence: shows a readable message instead of a blank page. */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('Unhandled UI error', error, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-background p-6">
          <div role="alert" className="max-w-md rounded-xl border border-line bg-surface p-6 text-center">
            <AlertTriangle className="mx-auto mb-3 h-6 w-6 text-loss" aria-hidden="true" />
            <h1 className="text-base font-semibold text-fg">Something went wrong</h1>
            <p className="mt-1 text-sm text-muted-fg">
              The page hit an unexpected error. Your data was not changed.
            </p>
            <Button className="mt-4" onClick={() => window.location.reload()}>
              Reload the page
            </Button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
