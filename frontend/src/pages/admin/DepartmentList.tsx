import { useState, useEffect } from 'react';
import { Button } from '../../components/ui/Button';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { usePageMeta } from '../../hooks/usePageMeta';
import { getDepartments } from '../../services/admin.service';
import type { Department } from '../../types/api';
import { DepartmentForm } from './DepartmentForm';

export function DepartmentList() {
  const [departments, setDepartments] = useState<Department[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingDept, setEditingDept] = useState<Department | null>(null);

  usePageMeta({
    title: 'Departments — SmartAttend',
    description: 'Create and edit college departments.',
    noIndex: true,
  });

  const fetchDepartments = async () => {
    setIsLoading(true);
    try {
      setDepartments(await getDepartments());
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDepartments();
  }, []);

  if (isLoading) return <PageSkeleton />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="font-display text-4xl text-ink">Departments</h1>
        <Button onClick={() => { setEditingDept(null); setIsFormOpen(true); }}>Add department</Button>
      </div>

      <Table>
        <Thead>
          <Tr>
            <Th>Code</Th>
            <Th>Name</Th>
            <Th>Actions</Th>
          </Tr>
        </Thead>
        <Tbody>
          {departments.map((dept) => (
            <Tr key={dept.id}>
              <Td className="font-mono font-bold">{dept.code}</Td>
              <Td className="font-extrabold">{dept.name}</Td>
              <Td>
                <Button variant="secondary" size="sm" onClick={() => { setEditingDept(dept); setIsFormOpen(true); }}>
                  Edit
                </Button>
              </Td>
            </Tr>
          ))}
          {departments.length === 0 && (
            <Tr><Td colSpan={3} className="text-center text-muted py-8">No departments yet.</Td></Tr>
          )}
        </Tbody>
      </Table>

      <DepartmentForm
        isOpen={isFormOpen}
        onClose={(didChange) => { setIsFormOpen(false); setEditingDept(null); if (didChange) fetchDepartments(); }}
        department={editingDept}
      />
    </div>
  );
}
