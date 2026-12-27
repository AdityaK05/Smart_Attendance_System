import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent } from '../../components/ui/Card';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { usePageMeta } from '../../hooks/usePageMeta';
import { getDepartments, getHods, getAuditLogs } from '../../services/admin.service';
import type { AuditLogItem } from '../../types/api';

export function AdminDashboard() {
  const [stats, setStats] = useState({ departments: 0, hods: 0 });
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  usePageMeta({
    title: 'Admin home — SmartAttend',
    description: 'Manage departments, HOD accounts and audit history.',
    noIndex: true,
  });

  useEffect(() => {
    const fetchAll = async () => {
      try {
        const [deps, hodsList, audit] = await Promise.all([
          getDepartments(),
          getHods(),
          getAuditLogs({ limit: 8 }).catch(() => ({ total: 0, items: [] })),
        ]);
        setStats({ departments: deps.length, hods: hodsList.length });
        setAuditLogs(audit.items);
      } finally {
        setIsLoading(false);
      }
    };
    fetchAll();
  }, []);

  if (isLoading) return <PageSkeleton />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-ink">Admin home</h1>
        <p className="text-sm font-semibold text-muted mt-1">
          Set up departments and heads of department.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Link to="/admin/departments" className="block">
          <Card className="hover:bg-surface-alt h-full">
            <CardContent className="space-y-1">
              <p className="text-sm font-extrabold text-muted">Departments</p>
              <p className="font-display text-5xl text-ink tabular-nums">{stats.departments}</p>
              <p className="text-xs font-semibold text-muted">Click to add or edit</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/admin/hods" className="block">
          <Card className="hover:bg-surface-alt h-full">
            <CardContent className="space-y-1">
              <p className="text-sm font-extrabold text-muted">Heads of department</p>
              <p className="font-display text-5xl text-ink tabular-nums">{stats.hods}</p>
              <p className="text-xs font-semibold text-muted">Click to manage accounts</p>
            </CardContent>
          </Card>
        </Link>
        <Link to="/admin/analytics" className="block">
          <Card className="bg-blue text-[var(--white)] border-[var(--ink)] h-full">
            <CardContent className="space-y-1">
              <p className="text-sm font-extrabold opacity-90">System reports</p>
              <p className="font-display text-3xl pt-2">View & export</p>
              <p className="text-xs font-semibold opacity-90">CSV and PDF summaries</p>
            </CardContent>
          </Card>
        </Link>
      </div>

      <section className="space-y-3">
        <h2 className="font-body text-base font-extrabold text-ink">Recent activity</h2>
        <Table>
          <Thead>
            <Tr>
              <Th>Action</Th>
              <Th>Target</Th>
              <Th>By</Th>
              <Th>When</Th>
            </Tr>
          </Thead>
          <Tbody>
            {auditLogs.length === 0 ? (
              <Tr><Td colSpan={4} className="text-center text-muted py-6">No recent entries.</Td></Tr>
            ) : (
              auditLogs.map((log) => (
                <Tr key={log.id}>
                  <Td className="font-extrabold">{log.action.replace(/_/g, ' ')}</Td>
                  <Td>{log.entity_type} #{log.entity_id}</Td>
                  <Td>{log.actor_email || 'System'}</Td>
                  <Td className="tabular-nums">{new Date(log.created_at).toLocaleString('en-IN')}</Td>
                </Tr>
              ))
            )}
          </Tbody>
        </Table>
      </section>
    </div>
  );
}
