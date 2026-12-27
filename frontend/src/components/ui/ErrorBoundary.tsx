import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Button } from './Button';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('UI ErrorBoundary caught error:', error.message, info.componentStack);
  }

  handleRetry = () => {
    this.setState({ hasError: false });
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      return (
        <main className="min-h-[100svh] flex items-center justify-center bg-[var(--bg)] p-6">
          <div className="max-w-md w-full bg-surface border-2 border-border-ink rounded-[16px] p-6 text-center space-y-4">
            <h1 className="font-display text-3xl text-ink">Something went wrong</h1>
            <p className="text-muted text-sm">
              We hit an unexpected problem showing this page. Try reloading.
            </p>
            <Button onClick={this.handleRetry}>Retry</Button>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}
