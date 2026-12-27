import { Link, Outlet } from 'react-router-dom';
import { ThemeToggle } from '../components/ui/ThemeToggle';

export function AuthLayout() {
  return (
    <div className="min-h-[100svh] bg-[var(--bg)] flex flex-col">
      <header className="app-container py-5 flex items-center justify-between gap-4">
        <Link to="/" className="font-display text-2xl text-ink whitespace-nowrap">
          SmartAttend
        </Link>
        <ThemeToggle />
      </header>

      <main className="flex-1 flex items-center justify-center px-4 pb-12">
        <div className="w-full max-w-md bg-surface border-2 border-border-ink rounded-[16px] p-6 sm:p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
