export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`skeleton-block ${className}`} aria-hidden="true" />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-5" aria-busy="true" aria-label="Loading page">
      <Skeleton className="h-9 w-56" />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Skeleton className="h-28 w-full rounded-[16px]" />
        <Skeleton className="h-28 w-full rounded-[16px]" />
        <Skeleton className="h-28 w-full rounded-[16px]" />
      </div>
      <Skeleton className="h-64 w-full rounded-[16px]" />
    </div>
  );
}
