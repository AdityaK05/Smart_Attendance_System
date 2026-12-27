import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { usePageMeta } from '../../hooks/usePageMeta';
import { analyticsService } from '../../services/analytics.service';
import { reportService } from '../../services/report.service';
import { getErrorDetail, type TeacherAnalyticsResponse } from '../../types/api';
import { Download, FileText, Printer } from 'lucide-react';

export function TeacherAnalytics() {
  const [analytics, setAnalytics] = useState<TeacherAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [exporting, setExporting] = useState(false);

  usePageMeta({
    title: 'Class reports — SmartAttend',
    description: 'Attendance statistics and exports for your classes.',
    noIndex: true,
  });

  const loadData = async (from?: string, to?: string) => {
    setLoading(true);
    try {
      const data = await analyticsService.getTeacherAnalytics(from || undefined, to || undefined);
      setAnalytics(data);
      setError('');
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not load class reports.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleExport = async (kind: 'csv' | 'pdf') => {
    setExporting(true);
    try {
      if (kind === 'csv') await reportService.downloadTeacherCsv(fromDate || undefined, toDate || undefined);
      else await reportService.downloadTeacherPdf(fromDate || undefined, toDate || undefined);
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not export report.'));
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl text-ink">Class reports</h1>
          <p className="text-sm font-semibold text-muted mt-1">
            Summary for all registers you have saved.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap hide-on-print">
          <Button variant="secondary" size="sm" onClick={() => handleExport('csv')} disabled={exporting || !analytics}>
            <FileText className="w-4 h-4" /> CSV
          </Button>
          <Button variant="secondary" size="sm" onClick={() => handleExport('pdf')} disabled={exporting || !analytics}>
            <Download className="w-4 h-4" /> PDF
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()} disabled={!analytics}>
            <Printer className="w-4 h-4" /> Print
          </Button>
        </div>
      </div>

      <form
        onSubmit={(e) => { e.preventDefault(); loadData(fromDate, toDate); }}
        className="flex flex-wrap items-end gap-3 bg-surface border-2 border-border-ink rounded-[16px] p-4 hide-on-print"
      >
        <div className="flex flex-col gap-1">
          <label htmlFor="tch-from" className="text-xs font-extrabold text-muted">From</label>
          <input id="tch-from" type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)}
            className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-sm font-semibold" />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="tch-to" className="text-xs font-extrabold text-muted">To</label>
          <input id="tch-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)}
            className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-sm font-semibold" />
        </div>
        <Button type="submit" variant="secondary">Apply</Button>
      </form>

      <ErrorMessage message={error} />

      {loading ? (
        <PageSkeleton />
      ) : analytics ? (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Classes saved</p>
              <p className="font-display text-4xl text-ink tabular-nums">{analytics.total_sessions}</p>
            </div>
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Present</p>
              <p className="font-display text-4xl text-success tabular-nums">{analytics.present_count}</p>
            </div>
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Absent</p>
              <p className="font-display text-4xl text-danger tabular-nums">{analytics.absent_count}</p>
            </div>
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Average rate</p>
              <p className="font-display text-4xl text-blue tabular-nums">{analytics.attendance_percentage}%</p>
            </div>
          </div>

          <Table>
            <Thead>
              <Tr>
                <Th>USN</Th>
                <Th>Name</Th>
                <Th>Classes</Th>
                <Th>Present</Th>
                <Th>Absent</Th>
                <Th>Rate</Th>
              </Tr>
            </Thead>
            <Tbody>
              {analytics.student_stats.length === 0 ? (
                <Tr><Td colSpan={6} className="text-center text-muted py-6">No saved classes in this range.</Td></Tr>
              ) : (
                analytics.student_stats.map((s) => (
                  <Tr key={s.student_id}>
                    <Td className="font-mono font-bold">{s.usn}</Td>
                    <Td className="font-extrabold">{s.name}</Td>
                    <Td className="tabular-nums">{s.total_classes}</Td>
                    <Td className="tabular-nums text-success font-extrabold">{s.present_count}</Td>
                    <Td className="tabular-nums text-danger font-extrabold">{s.absent_count}</Td>
                    <Td className={`tabular-nums font-extrabold ${s.attendance_percentage < 75 ? 'text-danger' : 'text-ink'}`}>
                      {s.attendance_percentage}%
                    </Td>
                  </Tr>
                ))
              )}
            </Tbody>
          </Table>
        </>
      ) : null}
    </div>
  );
}
