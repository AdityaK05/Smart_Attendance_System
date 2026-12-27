import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { usePageMeta } from '../../hooks/usePageMeta';
import { getTodaySessions, createSession } from '../../services/attendance.service';
import { getSubjects } from '../../services/academics.service';
import { getErrorDetail, type AttendanceSession, type SubjectItem } from '../../types/api';
import { Plus } from 'lucide-react';

export function AttendancePortal() {
  const navigate = useNavigate();
  const [sessions, setSessions] = useState<AttendanceSession[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [creating, setCreating] = useState(false);

  const [showForm, setShowForm] = useState(false);
  const [semester, setSemester] = useState(5);
  const [section, setSection] = useState('A');
  const [periodNumber, setPeriodNumber] = useState(1);
  const [subjectId, setSubjectId] = useState('');

  usePageMeta({
    title: 'Registers — SmartAttend',
    description: 'Start or open a class attendance register.',
    noIndex: true,
  });

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [sessData, subjData] = await Promise.all([
          getTodaySessions(),
          getSubjects().catch(() => []),
        ]);
        setSessions(sessData);
        setSubjects(subjData);
        setError('');
      } catch (err: unknown) {
        setError(getErrorDetail(err, 'Could not load today’s registers.'));
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const handleCreateSession = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setCreating(true);
      setError('');
      const created = await createSession({
        semester,
        section: section.trim().toUpperCase(),
        period_number: periodNumber,
        subject_id: subjectId ? Number(subjectId) : undefined,
      });
      setShowForm(false);
      navigate(`/teacher/attendance/${created.id}`);
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not start this register.'));
    } finally {
      setCreating(false);
    }
  };

  const today = new Date().toLocaleDateString('en-IN', {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl text-ink">Class registers</h1>
          <p className="text-sm font-semibold text-muted mt-1">{today}</p>
        </div>
        <Button onClick={() => setShowForm((v) => !v)}>
          <Plus className="w-4 h-4" />
          New register
        </Button>
      </div>

      <ErrorMessage message={error} />

      {showForm && (
        <Card>
          <CardContent>
            <form onSubmit={handleCreateSession} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 items-end">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="sem" className="text-sm font-extrabold text-ink">Semester</label>
                <select
                  id="sem"
                  value={semester}
                  onChange={(e) => setSemester(Number(e.target.value))}
                  className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold"
                >
                  {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                    <option key={s} value={s}>Semester {s}</option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="sec" className="text-sm font-extrabold text-ink">Section</label>
                <input
                  id="sec"
                  value={section}
                  onChange={(e) => setSection(e.target.value.toUpperCase())}
                  maxLength={10}
                  required
                  className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold"
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="period" className="text-sm font-extrabold text-ink">Period</label>
                <select
                  id="period"
                  value={periodNumber}
                  onChange={(e) => setPeriodNumber(Number(e.target.value))}
                  className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold"
                >
                  {[1, 2, 3, 4, 5, 6, 7, 8].map((p) => (
                    <option key={p} value={p}>Period {p}</option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="subj" className="text-sm font-extrabold text-ink">Subject</label>
                <select
                  id="subj"
                  value={subjectId}
                  onChange={(e) => setSubjectId(e.target.value)}
                  className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold"
                >
                  <option value="">General class</option>
                  {subjects.map((subj) => (
                    <option key={subj.id} value={subj.id}>
                      {subj.name} ({subj.code})
                    </option>
                  ))}
                </select>
              </div>
              <Button type="submit" isLoading={creating}>
                Start register
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {loading ? (
        <PageSkeleton />
      ) : sessions.length === 0 ? (
        <Card>
          <CardContent className="text-center py-10 space-y-3">
            <h2 className="font-display text-2xl text-ink">No registers today</h2>
            <p className="text-sm font-semibold text-muted">
              Start a register for your class and scan the room with one photo.
            </p>
            <Button onClick={() => setShowForm(true)}>Start a register</Button>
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
                  <div className="font-extrabold text-ink text-lg">
                    Sem {s.semester} {s.section}
                  </div>
                  <Badge variant={s.status === 'submitted' ? 'success' : 'warning'}>
                    {s.status === 'submitted' ? 'Saved' : 'Open'}
                  </Badge>
                </div>
                <p className="text-sm font-semibold text-muted">
                  {s.subject_name || 'General class'} · Period {s.period_number}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
