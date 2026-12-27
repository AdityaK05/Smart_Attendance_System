import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { usePageMeta } from '../../hooks/usePageMeta';
import { analyticsService } from '../../services/analytics.service';
import { reportService } from '../../services/report.service';
import { getErrorDetail, type AdminAnalyticsResponse } from '../../types/api';
import { Download, FileText, Printer } from 'lucide-react';

export function AdminAnalytics() {
  const [analytics, setAnalytics] = useState<AdminAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [exporting, setExporting] = useState(false);

  usePageMeta({
    title: 'System reports — SmartAttend',
    description: 'Attendance overview across every department.',
    noIndex: true,
  });

  const loadData = async (from?: string, to?: string) => {
    setLoading(true);
    try {
      const data = await analyticsService.getAdminAnalytics(from || undefined, to || undefined);
      setAnalytics(data);
      setError('');
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not load reports.'));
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
      if (kind === 'csv') await reportService.downloadAdminCsv(fromDate || undefined, toDate || undefined);
      else await reportService.downloadAdminPdf(fromDate || undefined, toDate || undefined);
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
          <h1 className="font-display text-4xl text-ink">System reports</h1>
          <p className="text-sm font-semibold text-muted mt-1">
            Attendance summary across all departments.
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
          <label htmlFor="adm-from" className="text-xs font-extrabold text-muted">From</label>
          <input id="adm-from" type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)}
            className="min-h-[44px] px-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink text-sm font-semibold" />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="adm-to" className="text-xs font-extrabold text-muted">To</label>
          <input id="adm-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)}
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
              <p className="text-xs font-extrabold text-muted">Departments</p>
              <p className="font-display text-4xl text-ink tabular-nums">{analytics.total_departments_active}</p>
            </div>
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Classes held</p>
              <p className="font-display text-4xl text-ink tabular-nums">{analytics.total_sessions}</p>
            </div>
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Present marks</p>
              <p className="font-display text-4xl text-success tabular-nums">{analytics.present_count}</p>
            </div>
            <div className="bg-surface border-2 border-border-ink rounded-[16px] p-4">
              <p className="text-xs font-extrabold text-muted">Overall rate</p>
              <p className="font-display text-4xl text-blue tabular-nums">{analytics.attendance_percentage}%</p>
            </div>
          </div>

          <section className="space-y-3">
            <h2 className="font-body text-base font-extrabold text-ink">By department</h2>
            <Table>
              <Thead>
                <Tr>
                  <Th>Department</Th>
                  <Th>Classes</Th>
                  <Th>Rate</Th>
                  <Th className="w-56">Progress</Th>
                </Tr>
              </Thead>
              <Tbody>
                {analytics.department_stats.length === 0 ? (
                  <Tr><Td colSpan={4} className="text-center text-muted py-6">No data yet.</Td></Tr>
                ) : (
                  analytics.department_stats.map((d) => {
                    const pct = Math.round(d.attendance_percentage);
                    const low = d.total_sessions > 0 && d.attendance_percentage < 75;
                    return (
                      <Tr key={d.department_id}>
                        <Td className="font-extrabold">{d.department_name}</Td>
                        <Td className="tabular-nums">{d.total_sessions}</Td>
                        <Td className={`font-extrabold tabular-nums ${low ? 'text-danger' : 'text-ink'}`}>{d.attendance_percentage}%</Td>
                        <Td>
                          <div className="h-2.5 w-full min-w-[140px] rounded-full bg-line overflow-hidden">
                            <div className={`h-full rounded-full ${low ? 'bg-danger' : 'bg-blue'}`} style={{ width: `${Math.min(100, pct)}%` }} />
                          </div>
                        </Td>
                      </Tr>
                    );
                  })
                )}
              </Tbody>
            </Table>
          </section>
        </>
      ) : null}
    </div>
  );
}
