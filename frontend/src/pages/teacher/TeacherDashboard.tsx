import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { useAuth } from '../../hooks/useAuth';
import { usePageMeta } from '../../hooks/usePageMeta';
import { getTodaySessions } from '../../services/attendance.service';
import { getDisputes } from '../../services/academics.service';
import { getReRegistrationRequests } from '../../services/face.service';
import type { AttendanceSession, DisputeItem, ReRegistrationRequestItem } from '../../types/api';
import { resolveDispute } from '../../services/academics.service';
import { approveReRegistration, rejectReRegistration } from '../../services/face.service';
import { useToast } from '../../components/ui/Toast';
import { PageSkeleton } from '../../components/ui/Skeleton';

export function TeacherDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [sessions, setSessions] = useState<AttendanceSession[]>([]);
  const [disputes, setDisputes] = useState<DisputeItem[]>([]);
  const [reRegRequests, setReRegRequests] = useState<ReRegistrationRequestItem[]>([]);
  const [loading, setLoading] = useState(true);

  usePageMeta({
    title: 'Teacher home — SmartAttend',
    description: 'Open today’s register, review face re-enrolment requests and disputes.',
    noIndex: true,
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [s, d, r] = await Promise.all([
        getTodaySessions().catch(() => []),
        getDisputes().catch(() => []),
        getReRegistrationRequests().catch(() => []),
      ]);
      setSessions(s);
      setDisputes(d.filter((item) => item.status === 'pending'));
      setReRegRequests(r);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleDispute = async (id: number, status: 'approved' | 'rejected') => {
    try {
      await resolveDispute(id, status);
      showToast(status === 'approved' ? 'Marked present.' : 'Dispute declined.', 'success');
      loadAll();
    } catch {
      showToast('Could not update dispute.', 'error');
    }
  };

  const handleReReg = async (id: number, approve: boolean) => {
    try {
      if (approve) await approveReRegistration(id);
      else await rejectReRegistration(id);
      showToast(approve ? 'Re-enrolment approved.' : 'Request declined.', 'success');
      loadAll();
    } catch {
      showToast('Could not update request.', 'error');
    }
  };

  if (loading) return <PageSkeleton />;

  const firstName = (user?.full_name || user?.email || 'Teacher').split(' ')[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl text-ink">Hi, {firstName}</h1>
          <p className="text-sm font-semibold text-muted mt-1">
            {sessions.length > 0
              ? `${sessions.length} class register(s) started today.`
              : 'Start a register when your class is ready.'}
          </p>
        </div>
        <Button onClick={() => navigate('/teacher/attendance')}>Open registers</Button>
      </div>

      {/* Today's sessions */}
      <section className="space-y-3">
        <h2 className="font-body text-base font-extrabold text-ink">Today’s classes</h2>
        {sessions.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <p className="text-sm font-semibold text-muted">
                No classes opened yet today. Start one to scan the room.
              </p>
              <Button variant="secondary" onClick={() => navigate('/teacher/attendance')}>
                Start a class
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {sessions.map((s) => (
              <Card
                key={s.id}
                className="cursor-pointer hover:bg-surface-alt"
                onClick={() => navigate(`/teacher/attendance/${s.id}`)}
              >
                <CardContent className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-extrabold text-ink">
                      Sem {s.semester} {s.section}
                      {s.subject_name ? ` · ${s.subject_name}` : ''}
                    </div>
                    <Badge variant={s.status === 'submitted' ? 'success' : 'warning'}>
                      {s.status === 'submitted' ? 'Saved' : 'Open'}
                    </Badge>
                  </div>
                  <p className="text-xs font-semibold text-muted tabular-nums">
                    Period {s.period_number} · {s.date}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </section>

      {/* Pending Disputes */}
      {disputes.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-body text-base font-extrabold text-ink">Attendance mistakes to check</h2>
          <div className="space-y-3">
            {disputes.map((d) => (
              <Card key={d.id}>
                <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <p className="font-extrabold text-ink">
                      {d.student_name} ({d.student_usn})
                    </p>
                    <p className="text-xs font-semibold text-muted">
                      {d.subject_name} · {d.session_date}
                    </p>
                    <p className="text-sm font-semibold text-ink">{d.reason}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button size="sm" onClick={() => handleDispute(d.id, 'approved')}>
                      Mark present
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => handleDispute(d.id, 'rejected')}>
                      Keep absent
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      )}

      {/* Pending Face Re-enrolment Requests */}
      {reRegRequests.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-body text-base font-extrabold text-ink">Face update requests</h2>
          <div className="space-y-3">
            {reRegRequests.map((req) => (
              <Card key={req.id}>
                <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <p className="font-extrabold text-ink">
                      {req.student_name} ({req.student_usn})
                    </p>
                    <p className="text-sm font-semibold text-muted">{req.reason || 'Asked to update their face photo.'}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button size="sm" onClick={() => handleReReg(req.id, true)}>
                      Approve
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => handleReReg(req.id, false)}>
                      Decline
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
