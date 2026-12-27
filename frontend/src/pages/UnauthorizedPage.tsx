import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { usePageMeta } from '../hooks/usePageMeta';

export function UnauthorizedPage() {
  const { user } = useAuth();

  usePageMeta({
    title: 'Access denied — SmartAttend',
    description: 'You do not have permission to view this page.',
    noIndex: true,
  });

  let backLink = '/';
  if (user?.role === 'primary_admin') backLink = '/admin';
  else if (user?.role === 'hod') backLink = '/hod';
  else if (user?.role === 'teacher') backLink = '/teacher';
  else if (user?.role === 'student') backLink = '/student';

  return (
    <div className="space-y-4 text-center py-4">
      <h1 className="font-display text-3xl text-ink">Access denied</h1>
      <p className="text-sm font-semibold text-muted">
        You do not have permission to open this page.
      </p>
      <Link
        to={backLink}
        className="btn-primary-solid inline-flex items-center justify-center min-h-[44px] px-5 rounded-[12px] text-sm font-extrabold"
      >
        Back to home
      </Link>
    </div>
  );
}
