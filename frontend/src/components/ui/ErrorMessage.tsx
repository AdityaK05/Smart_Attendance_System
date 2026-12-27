import { AlertCircle } from 'lucide-react';

export function ErrorMessage({ message }: { message?: string }) {
  if (!message) return null;

  return (
    <div
      className="bg-surface-danger border-2 border-danger text-danger px-4 py-3 rounded-[12px] text-sm font-extrabold flex items-start gap-2.5"
      role="alert"
    >
      <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}
