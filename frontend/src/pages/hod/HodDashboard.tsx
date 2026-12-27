import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import {
  getTeachers,
  getStudents,
  getTransfers,
  approveTransfer,
  rejectTransfer,
} from '../../services/hod.service';
import { getReRegistrationRequests, approveReRegistration, rejectReRegistration } from '../../services/face.service';
import type { ReRegistrationRequestItem, StudentTransferRecord } from '../../types/api';

export function HodDashboard() {
  const { showToast } = useToast();
  const [stats, setStats] = useState({ teachers: 0, students: 0 });
  const [transfers, setTransfers] = useState<StudentTransferRecord[]>([]);
  const [reRegs, setReRegs] = useState<ReRegistrationRequestItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  usePageMeta({
    title: 'HOD home — SmartAttend',
    description: 'Manage teachers, students, transfers and department reports.',
    noIndex: true,
  });

  const loadAll = async () => {
    setIsLoading(true);
    try {
      const [teachers, students, txList, rrList] = await Promise.all([
        getTeachers(),
        getStudents(),
        getTransfers().catch(() => []),
        getReRegistrationRequests().catch(() => []),
      ]);
      setStats({ teachers: teachers.length, students: students.length });
      setTransfers(txList.filter((t) => t.status === 'pending'));
      setReRegs(rrList);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleTransferDecision = async (id: number, approve: boolean) => {
    try {
      if (approve) await approveTransfer(id);
      else await rejectTransfer(id);
      showToast(approve ? 'Transfer approved.' : 'Transfer declined.', 'success');
      loadAll();
    } catch {
      showToast('Only the receiving HOD can decide this transfer.', 'error');
    }
  };

  const handleReReg = async (id: number, approve: boolean) => {
    try {
      if (approve) await approveReRegistration(id);
      else await rejectReRegistration(id);
      showToast(approve ? 'Face update approved.' : 'Request declined.', 'success');
      loadAll();
    } catch {
      showToast('Could not update request.', 'error');
    }
  };

  if (isLoading) return <PageSkeleton />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-ink">Department home</h1>
        <p className="text-sm font-semibold text-muted mt-1">
          Teachers, students, transfers and attendance reports.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Link to="/hod/teachers" className="block">
          <Card className="hover:bg-surface-alt h-full">
            <CardContent className="space-y-1">
              <p className="text-sm font-extrabold text-muted">Teachers</p>
              <p className="font-display text-5xl text-ink tabular-nums">{stats.teachers}</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/hod/students" className="block">
          <Card className="hover:bg-surface-alt h-full">
            <CardContent className="space-y-1">
              <p className="text-sm font-extrabold text-muted">Students</p>
              <p className="font-display text-5xl text-ink tabular-nums">{stats.students}</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/hod/analytics" className="block">
          <Card className="bg-blue text-[var(--white)] border-[var(--ink)] h-full">
            <CardContent className="space-y-1">
              <p className="text-sm font-extrabold opacity-90">Reports</p>
              <p className="font-display text-3xl pt-2">View & export</p>
            </CardContent>
          </Card>
        </Link>
      </div>

      {transfers.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-body text-base font-extrabold text-ink">Pending transfers</h2>
          {transfers.map((t) => (
            <Card key={t.id}>
              <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <p className="font-extrabold text-ink">{t.student_name} ({t.student_usn})</p>
                  <p className="text-xs font-semibold text-muted">
                    Sem {t.from_semester}{t.from_section} → Sem {t.to_semester}{t.to_section}
                    {t.reason ? ` · ${t.reason}` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Button size="sm" onClick={() => handleTransferDecision(t.id, true)}>Approve</Button>
                  <Button size="sm" variant="secondary" onClick={() => handleTransferDecision(t.id, false)}>Decline</Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </section>
      )}

      {reRegs.length > 0 && (
        <section className="space-y-3">
          <h2 className="font-body text-base font-extrabold text-ink">Face update requests</h2>
          {reRegs.map((r) => (
            <Card key={r.id}>
              <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <p className="font-extrabold text-ink">{r.student_name} ({r.student_usn})</p>
                  <p className="text-xs font-semibold text-muted">{r.reason || 'Requested face update'}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Button size="sm" onClick={() => handleReReg(r.id, true)}>Approve</Button>
                  <Button size="sm" variant="secondary" onClick={() => handleReReg(r.id, false)}>Decline</Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </section>
      )}
    </div>
  );
}
