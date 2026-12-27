import { useState, useEffect } from 'react';
import { Button } from '../../components/ui/Button';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Modal } from '../../components/ui/Modal';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import {
  getTeachers,
  deactivateTeacher,
  activateTeacher,
  resetTeacherPassword,
} from '../../services/hod.service';
import type { TeacherResponse } from '../../types/api';
import { TeacherForm } from './TeacherForm';

export function TeacherList() {
  const { showToast } = useToast();
  const [teachers, setTeachers] = useState<TeacherResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingTeacher, setEditingTeacher] = useState<TeacherResponse | null>(null);
  const [deactivateDialog, setDeactivateDialog] = useState<{ isOpen: boolean; id: number | null }>({ isOpen: false, id: null });
  const [isDeactivating, setIsDeactivating] = useState(false);
  const [tempPwdModal, setTempPwdModal] = useState<string | null>(null);

  usePageMeta({
    title: 'Teachers — SmartAttend',
    description: 'Manage teachers in your department.',
    noIndex: true,
  });

  const fetchTeachers = async () => {
    setIsLoading(true);
    try {
      setTeachers(await getTeachers());
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchTeachers();
  }, []);

  const handleDeactivateConfirm = async () => {
    if (!deactivateDialog.id) return;
    setIsDeactivating(true);
    try {
      await deactivateTeacher(deactivateDialog.id);
      showToast('Teacher deactivated.', 'success');
      fetchTeachers();
    } catch {
      showToast('Could not deactivate teacher.', 'error');
    } finally {
      setIsDeactivating(false);
      setDeactivateDialog({ isOpen: false, id: null });
    }
  };

  const handleResetPassword = async (id: number) => {
    try {
      const res = await resetTeacherPassword(id);
      setTempPwdModal(res.temporary_password);
    } catch {
      showToast('Could not reset password.', 'error');
    }
  };

  const handleActivate = async (id: number) => {
    try {
      await activateTeacher(id);
      showToast('Teacher activated.', 'success');
      fetchTeachers();
    } catch {
      showToast('Could not activate teacher.', 'error');
    }
  };

  if (isLoading) return <PageSkeleton />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="font-display text-4xl text-ink">Teachers</h1>
        <Button onClick={() => { setEditingTeacher(null); setIsFormOpen(true); }}>Add teacher</Button>
      </div>

      <Table>
        <Thead>
          <Tr>
            <Th>Employee ID</Th>
            <Th>Name</Th>
            <Th>Status</Th>
            <Th>Actions</Th>
          </Tr>
        </Thead>
        <Tbody>
          {teachers.map((t) => (
            <Tr key={t.id}>
              <Td className="font-mono font-bold">{t.profile?.employee_id || '—'}</Td>
              <Td className="font-extrabold">{t.profile?.name || '—'}</Td>
              <Td><StatusBadge status={t.is_active} /></Td>
              <Td>
                <div className="flex items-center gap-2">
                  <Button variant="secondary" size="sm" onClick={() => { setEditingTeacher(t); setIsFormOpen(true); }}>
                    Edit
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => handleResetPassword(t.id)}>
                    Reset password
                  </Button>
                  {t.is_active ? (
                    <Button variant="danger" size="sm" onClick={() => setDeactivateDialog({ isOpen: true, id: t.id })}>
                      Deactivate
                    </Button>
                  ) : (
                    <Button variant="secondary" size="sm" onClick={() => handleActivate(t.id)}>
                      Activate
                    </Button>
                  )}
                </div>
              </Td>
            </Tr>
          ))}
          {teachers.length === 0 && (
            <Tr><Td colSpan={4} className="text-center text-muted py-8">No teachers added yet.</Td></Tr>
          )}
        </Tbody>
      </Table>

      <TeacherForm
        isOpen={isFormOpen}
        onClose={(didChange) => { setIsFormOpen(false); setEditingTeacher(null); if (didChange) fetchTeachers(); }}
        teacher={editingTeacher}
      />

      <ConfirmDialog
        isOpen={deactivateDialog.isOpen}
        title="Deactivate teacher?"
        message="They will be signed out right away and cannot sign in until reactivated."
        confirmLabel="Deactivate"
        isDestructive
        isLoading={isDeactivating}
        onCancel={() => setDeactivateDialog({ isOpen: false, id: null })}
        onConfirm={handleDeactivateConfirm}
      />

      <Modal isOpen={Boolean(tempPwdModal)} onClose={() => setTempPwdModal(null)} title="Temporary password">
        <div className="space-y-4">
          <p className="text-sm font-semibold text-muted">Share this password safely. It is shown only once.</p>
          <div className="bg-surface-alt border-2 border-border-ink rounded-[12px] p-4 font-mono text-center text-lg font-bold select-all">
            {tempPwdModal}
          </div>
          <div className="flex justify-end"><Button onClick={() => setTempPwdModal(null)}>Done</Button></div>
        </div>
      </Modal>
    </div>
  );
}
