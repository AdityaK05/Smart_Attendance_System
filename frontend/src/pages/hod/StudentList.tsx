import { useState, useEffect, useCallback, useRef } from 'react';
import { Button } from '../../components/ui/Button';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Modal } from '../../components/ui/Modal';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import { getStudents, removeStudent, resetStudentPassword, importStudentsCsv } from '../../services/hod.service';
import { getErrorDetail, type StudentResponse } from '../../types/api';
import { StudentForm } from './StudentForm';
import { StudentTransferDialog } from './StudentTransferDialog';
import { Input } from '../../components/ui/Input';
import { Upload } from 'lucide-react';

export function StudentList() {
  const { showToast } = useToast();
  const csvInputRef = useRef<HTMLInputElement>(null);

  const [students, setStudents] = useState<StudentResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [semester, setSemester] = useState('');
  const [section, setSection] = useState('');
  const [usn, setUsn] = useState('');

  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState<StudentResponse | null>(null);
  const [transferDialog, setTransferDialog] = useState<{ isOpen: boolean; student: StudentResponse | null }>({ isOpen: false, student: null });
  const [removeDialog, setRemoveDialog] = useState<{ isOpen: boolean; id: number | null }>({ isOpen: false, id: null });
  const [isRemoving, setIsRemoving] = useState(false);
  const [tempPwdModal, setTempPwdModal] = useState<string | null>(null);
  const [importSummary, setImportSummary] = useState<{ created: number; errors: { row: number; usn: string; error: string }[] } | null>(null);

  usePageMeta({
    title: 'Students — SmartAttend',
    description: 'Manage department students, bulk CSV imports and transfers.',
    noIndex: true,
  });

  const fetchStudents = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await getStudents({
        semester: semester ? Number(semester) : undefined,
        section: section || undefined,
        usn: usn || undefined,
      });
      setStudents(data);
    } finally {
      setIsLoading(false);
    }
  }, [semester, section, usn]);

  useEffect(() => {
    fetchStudents();
  }, [fetchStudents]);

  const handleRemoveConfirm = async () => {
    if (!removeDialog.id) return;
    setIsRemoving(true);
    try {
      await removeStudent(removeDialog.id);
      showToast('Student removed.', 'success');
      fetchStudents();
    } catch {
      showToast('Could not remove student.', 'error');
    } finally {
      setIsRemoving(false);
      setRemoveDialog({ isOpen: false, id: null });
    }
  };

  const handleResetPassword = async (id: number) => {
    try {
      const res = await resetStudentPassword(id);
      setTempPwdModal(res.temporary_password);
    } catch {
      showToast('Could not reset password.', 'error');
    }
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await importStudentsCsv(file);
      setImportSummary(res);
      showToast(`Imported ${res.created} student(s).`, 'success');
      fetchStudents();
    } catch (err: unknown) {
      showToast(getErrorDetail(err, 'Could not import CSV file.'), 'error');
    } finally {
      e.target.value = '';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="font-display text-4xl text-ink">Students</h1>
        <div className="flex items-center gap-2 flex-wrap">
          <input ref={csvInputRef} type="file" accept=".csv,text/csv" className="hidden" onChange={handleCsvUpload} />
          <Button variant="secondary" onClick={() => csvInputRef.current?.click()}>
            <Upload className="w-4 h-4" /> Import CSV
          </Button>
          <Button onClick={() => { setEditingStudent(null); setIsFormOpen(true); }}>
            Add student
          </Button>
        </div>
      </div>

      <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4 flex flex-wrap gap-3 items-end">
        <Input label="USN" value={usn} onChange={(e) => setUsn(e.target.value)} className="w-full sm:w-44" />
        <div className="flex flex-col gap-1.5 w-full sm:w-32">
          <label htmlFor="filter-sem" className="text-sm font-extrabold text-ink">Semester</label>
          <select
            id="filter-sem"
            className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold"
            value={semester}
            onChange={(e) => setSemester(e.target.value)}
          >
            <option value="">All</option>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <Input label="Section" value={section} onChange={(e) => setSection(e.target.value.toUpperCase())} className="w-full sm:w-28" maxLength={10} />
        <Button variant="secondary" onClick={() => { setUsn(''); setSemester(''); setSection(''); }}>
          Clear
        </Button>
      </div>

      {isLoading ? (
        <PageSkeleton />
      ) : (
        <Table>
          <Thead>
            <Tr>
              <Th>USN</Th>
              <Th>Name</Th>
              <Th>Class</Th>
              <Th>Status</Th>
              <Th>Actions</Th>
            </Tr>
          </Thead>
          <Tbody>
            {students.map((student) => (
              <Tr key={student.id}>
                <Td className="font-mono font-bold">{student.profile?.usn || '—'}</Td>
                <Td className="font-extrabold">{student.profile?.name || '—'}</Td>
                <Td className="tabular-nums">Sem {student.profile?.current_semester} {student.profile?.current_section}</Td>
                <Td><StatusBadge status={student.profile?.status || 'active'} /></Td>
                <Td>
                  <div className="flex items-center gap-2">
                    <Button variant="secondary" size="sm" onClick={() => { setEditingStudent(student); setIsFormOpen(true); }}>
                      Edit
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => handleResetPassword(student.id)}>
                      Reset password
                    </Button>
                    {student.profile?.status === 'active' && (
                      <>
                        <Button variant="secondary" size="sm" onClick={() => setTransferDialog({ isOpen: true, student })}>
                          Transfer
                        </Button>
                        <Button variant="danger" size="sm" onClick={() => setRemoveDialog({ isOpen: true, id: student.id })}>
                          Remove
                        </Button>
                      </>
                    )}
                  </div>
                </Td>
              </Tr>
            ))}
            {students.length === 0 && (
              <Tr><Td colSpan={5} className="text-center text-muted py-8">No students match those filters.</Td></Tr>
            )}
          </Tbody>
        </Table>
      )}

      <StudentForm
        isOpen={isFormOpen}
        onClose={(didChange) => { setIsFormOpen(false); setEditingStudent(null); if (didChange) fetchStudents(); }}
        student={editingStudent}
      />

      {transferDialog.student && (
        <StudentTransferDialog
          isOpen={transferDialog.isOpen}
          onClose={(didChange) => { setTransferDialog({ isOpen: false, student: null }); if (didChange) fetchStudents(); }}
          student={transferDialog.student}
        />
      )}

      <ConfirmDialog
        isOpen={removeDialog.isOpen}
        title="Remove student?"
        message="Students with past attendance are deactivated so history stays intact."
        confirmLabel="Remove"
        isDestructive
        isLoading={isRemoving}
        onCancel={() => setRemoveDialog({ isOpen: false, id: null })}
        onConfirm={handleRemoveConfirm}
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

      <Modal isOpen={Boolean(importSummary)} onClose={() => setImportSummary(null)} title="CSV import summary">
        <div className="space-y-4">
          <p className="text-sm font-extrabold text-ink">Created {importSummary?.created ?? 0} student(s).</p>
          {importSummary && importSummary.errors.length > 0 && (
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {importSummary.errors.map((err, i) => (
                <div key={i} className="text-xs font-semibold text-danger bg-surface-danger border-2 border-danger rounded-[10px] p-2.5">
                  Row {err.row} ({err.usn || 'blank'}): {err.error}
                </div>
              ))}
            </div>
          )}
          <div className="flex justify-end"><Button onClick={() => setImportSummary(null)}>Done</Button></div>
        </div>
      </Modal>
    </div>
  );
}
