import { useState, useEffect } from 'react';
import { Button } from '../../components/ui/Button';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Modal } from '../../components/ui/Modal';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import { getHods, getDepartments, deactivateHod, activateHod, resetHodPassword } from '../../services/admin.service';
import type { HODResponse, Department } from '../../types/api';
import { HodForm } from './HodForm';

export function HodList() {
  const { showToast } = useToast();
  const [hods, setHods] = useState<HODResponse[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingHod, setEditingHod] = useState<HODResponse | null>(null);
  const [deactivateDialog, setDeactivateDialog] = useState<{ isOpen: boolean; id: number | null }>({ isOpen: false, id: null });
  const [isDeactivating, setIsDeactivating] = useState(false);
  const [tempPwdModal, setTempPwdModal] = useState<string | null>(null);

  usePageMeta({
    title: 'HODs — SmartAttend',
    description: 'Manage heads of department accounts.',
    noIndex: true,
  });

  const fetchData = async () => {
    setIsLoading(true);
    try {
      const [hodsData, deptsData] = await Promise.all([getHods(), getDepartments()]);
      setHods(hodsData);
      setDepartments(deptsData);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleDeactivateConfirm = async () => {
    if (!deactivateDialog.id) return;
    setIsDeactivating(true);
    try {
      await deactivateHod(deactivateDialog.id);
      showToast('HOD deactivated.', 'success');
      fetchData();
    } catch {
      showToast('Could not deactivate HOD.', 'error');
    } finally {
      setIsDeactivating(false);
      setDeactivateDialog({ isOpen: false, id: null });
    }
  };

  const handleActivate = async (id: number) => {
    try {
      await activateHod(id);
      showToast('HOD activated again.', 'success');
      fetchData();
    } catch {
      showToast('Could not activate HOD.', 'error');
    }
  };

  const handleResetPassword = async (id: number) => {
    try {
      const res = await resetHodPassword(id);
      setTempPwdModal(res.temporary_password);
    } catch {
      showToast('Could not reset password.', 'error');
    }
  };

  const getDeptName = (deptId: number) =>
    departments.find((d) => d.id === deptId)?.name || `Dept ${deptId}`;

  if (isLoading) return <PageSkeleton />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="font-display text-4xl text-ink">Heads of department</h1>
        <Button onClick={() => { setEditingHod(null); setIsFormOpen(true); }}>Add HOD</Button>
      </div>

      <Table>
        <Thead>
          <Tr>
            <Th>Name</Th>
            <Th>Email</Th>
            <Th>Department</Th>
            <Th>Status</Th>
            <Th>Actions</Th>
          </Tr>
        </Thead>
        <Tbody>
          {hods.map((hod) => (
            <Tr key={hod.id}>
              <Td className="font-extrabold">{hod.name || '—'}</Td>
              <Td>{hod.email}</Td>
              <Td>{hod.department_name || getDeptName(hod.department_id)}</Td>
              <Td><StatusBadge status={hod.is_active} /></Td>
              <Td>
                <div className="flex items-center gap-2">
                  <Button variant="secondary" size="sm" onClick={() => { setEditingHod(hod); setIsFormOpen(true); }}>
                    Edit
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => handleResetPassword(hod.id)}>
                    Reset password
                  </Button>
                  {hod.is_active ? (
                    <Button variant="danger" size="sm" onClick={() => setDeactivateDialog({ isOpen: true, id: hod.id })}>
                      Deactivate
                    </Button>
                  ) : (
                    <Button variant="secondary" size="sm" onClick={() => handleActivate(hod.id)}>
                      Activate
                    </Button>
                  )}
                </div>
              </Td>
            </Tr>
          ))}
          {hods.length === 0 && (
            <Tr><Td colSpan={5} className="text-center text-muted py-8">No HODs added yet.</Td></Tr>
          )}
        </Tbody>
      </Table>

      <HodForm
        isOpen={isFormOpen}
        onClose={(didChange) => { setIsFormOpen(false); setEditingHod(null); if (didChange) fetchData(); }}
        hod={editingHod}
        departments={departments}
      />

      <ConfirmDialog
        isOpen={deactivateDialog.isOpen}
        title="Deactivate HOD?"
        message="They will be signed out right away and cannot sign back in until you reactivate their account."
        confirmLabel="Deactivate"
        isDestructive
        isLoading={isDeactivating}
        onCancel={() => setDeactivateDialog({ isOpen: false, id: null })}
        onConfirm={handleDeactivateConfirm}
      />

      <Modal isOpen={Boolean(tempPwdModal)} onClose={() => setTempPwdModal(null)} title="Temporary password">
        <div className="space-y-4">
          <p className="text-sm font-semibold text-muted">
            Share this temporary password safely. It is shown only once.
          </p>
          <div className="bg-surface-alt border-2 border-border-ink rounded-[12px] p-4 font-mono text-center text-lg font-bold select-all">
            {tempPwdModal}
          </div>
          <div className="flex justify-end">
            <Button onClick={() => setTempPwdModal(null)}>Done</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
