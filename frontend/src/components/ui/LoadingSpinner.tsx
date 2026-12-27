export function LoadingSpinner({ text = 'Loading...' }: { text?: string }) {
  return (
    <div className="flex flex-col items-center justify-center p-8 gap-3" role="status" aria-live="polite">
      <div className="h-8 w-8 rounded-full border-4 border-line border-t-blue animate-spin" aria-hidden="true" />
      {text && <span className="text-muted text-sm font-extrabold">{text}</span>}
    </div>
  );
}
