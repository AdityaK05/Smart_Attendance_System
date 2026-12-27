import { useEffect, useState } from 'react';
import { StudentAvatar } from '../../components/brand/StudentAvatar';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { usePageMeta } from '../../hooks/usePageMeta';
import { analyticsService } from '../../services/analytics.service';
import { getNotifications, markAllNotificationsRead } from '../../services/academics.service';
import { getErrorDetail, type NotificationItem, type StudentAnalyticsResponse } from '../../types/api';

export function StudentDashboard() {
  const [data, setData] = useState<StudentAnalyticsResponse | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  usePageMeta({
    title: 'Home — SmartAttend',
    description: 'Check your bunk meter and subject-wise attendance.',
    noIndex: true,
  });

  useEffect(() => {
    const load = async () => {
      try {
        const [analytics, notifs] = await Promise.all([
          analyticsService.getStudentAnalytics(),
          getNotifications().catch(() => []),
        ]);
        setData(analytics);
        setNotifications(notifs.filter((n) => !n.is_read).slice(0, 3));
        setError('');
      } catch (err: unknown) {
        setError(getErrorDetail(err, 'Could not load your attendance right now.'));
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) return <PageSkeleton />;

  const firstName = (data?.student_name || 'Student').split(' ')[0];
  const canMiss = Math.max(0, data?.can_miss ?? 0);
  const mustAttend = Math.max(0, data?.must_attend ?? 0);
  const isBelow = (data?.total_classes ?? 0) > 0 && (data?.attendance_percentage ?? 100) < 75;
  const overall = Math.round(data?.attendance_percentage ?? 0);

  return (
    <div className="space-y-6">
      {/* Desktop-first Header */}
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl sm:text-5xl text-ink leading-tight">
            Hi, {firstName}
          </h1>
          <p className="text-sm font-semibold text-muted mt-1">
            {data?.semester ? `Sem ${data.semester}${data.section ? ` ${data.section}` : ''}` : ''}
            {data?.usn ? ` · ${data.usn}` : ''}
          </p>
        </div>
        <StudentAvatar seed={data?.student_name || data?.usn || 'student'} size={76} className="shrink-0" />
      </div>

      <ErrorMessage message={error} />

      {/* Unread shortage/dispute alerts */}
      {notifications.length > 0 && (
        <section className="bg-surface-check border-2 border-border-ink rounded-[16px] p-4 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-extrabold text-ink">Updates</h2>
            <button
              type="button"
              onClick={async () => {
                await markAllNotificationsRead();
                setNotifications([]);
              }}
              className="text-xs font-extrabold text-blue hover:underline cursor-pointer"
            >
              Clear all
            </button>
          </div>
          {notifications.map((n) => (
            <p key={n.id} className="text-sm font-semibold text-ink">
              <strong className="font-extrabold">{n.title}:</strong> {n.message}
            </p>
          ))}
        </section>
      )}

      {/* Desktop-first 2-column layout: Bunk meter sidebar + Subject cards grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <section
          className={`lg:col-span-4 rounded-[18px] border-2 border-[var(--ink)] p-6 space-y-2 ${
            isBelow ? 'bg-danger text-[var(--white)]' : 'bg-blue text-[var(--white)]'
          }`}
          aria-label="Bunk meter"
        >
          <p className="text-sm font-extrabold opacity-95">Bunk meter</p>
          <p className="font-display text-6xl leading-none tabular-nums">
            {isBelow ? mustAttend : canMiss}
          </p>
          <p className="text-base font-extrabold">
            {isBelow
              ? `class${mustAttend === 1 ? '' : 'es'} to attend to reach 75%`
              : `class${canMiss === 1 ? '' : 'es'} you can miss and stay at 75%`}
          </p>
          <div className="pt-4 mt-4 border-t-2 border-[var(--white)]/25 flex items-baseline justify-between">
            <span className="text-xs font-extrabold opacity-90">Overall</span>
            <span className="font-display text-3xl tabular-nums">{overall}%</span>
          </div>
        </section>

        <section className="lg:col-span-8 space-y-4">
          <h2 className="font-display text-2xl text-ink">By subject</h2>

          {!data?.subject_breakdown || data.subject_breakdown.length === 0 ? (
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-6 text-center">
              <p className="text-sm font-semibold text-muted">
                No classes recorded yet. Your subjects will show up once your teacher saves a register.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {data.subject_breakdown.map((subj) => {
                const pct = Math.round(subj.attendance_percentage);
                const low = subj.total_classes > 0 && subj.attendance_percentage < 75;
                const close = subj.total_classes > 0 && !low && subj.attendance_percentage < 82;
                const note = low
                  ? `Attend the next ${subj.must_attend} class${subj.must_attend === 1 ? '' : 'es'}`
                  : close
                    ? 'Close to the limit'
                    : 'On track';

                return (
                  <article
                    key={`${subj.subject_id ?? 'general'}-${subj.subject_name}`}
                    className={`rounded-[16px] border-2 border-border-ink p-4 space-y-2.5 ${
                      low ? 'bg-surface-danger' : 'bg-surface'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <h3 className="text-base font-extrabold text-ink truncate">
                        {subj.subject_name}
                      </h3>
                      <span className="text-base font-extrabold text-ink tabular-nums shrink-0">
                        {pct}%
                      </span>
                    </div>
                    <div
                      className="h-2.5 w-full rounded-full bg-line overflow-hidden"
                      role="progressbar"
                      aria-valuenow={pct}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-label={`${subj.subject_name} attendance`}
                    >
                      <div
                        className={`h-full rounded-full ${low ? 'bg-danger' : 'bg-blue'}`}
                        style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                      />
                    </div>
                    <p className="text-sm font-semibold text-muted">{note}</p>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
