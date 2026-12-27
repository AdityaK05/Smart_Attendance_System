import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { Table, Thead, Tbody, Tr, Th, Td } from '../../components/ui/Table';
import { Modal } from '../../components/ui/Modal';
import { ErrorMessage } from '../../components/ui/ErrorMessage';
import { PageSkeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../components/ui/Toast';
import { usePageMeta } from '../../hooks/usePageMeta';
import { analyticsService } from '../../services/analytics.service';
import { reportService } from '../../services/report.service';
import { createDispute } from '../../services/academics.service';
import { getErrorDetail, type StudentAnalyticsResponse, type StudentTrendData } from '../../types/api';
import { Download, FileText, Printer } from 'lucide-react';

export function StudentAttendance() {
  const { showToast } = useToast();
  const [analytics, setAnalytics] = useState<StudentAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [isExporting, setIsExporting] = useState(false);

  const [disputeTarget, setDisputeTarget] = useState<StudentTrendData | null>(null);
  const [disputeReason, setDisputeReason] = useState('');
  const [submittingDispute, setSubmittingDispute] = useState(false);

  usePageMeta({
    title: 'My history — SmartAttend',
    description: 'View your past classes, export reports and raise mistakes.',
    noIndex: true,
  });

  useEffect(() => {
    const load = async () => {
      try {
        const res = await analyticsService.getStudentAnalytics();
        setAnalytics(res);
        setError('');
      } catch (err: unknown) {
        setError(getErrorDetail(err, 'Could not load attendance history.'));
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const handleExport = async (kind: 'csv' | 'pdf') => {
    setIsExporting(true);
    try {
      if (kind === 'csv') await reportService.downloadStudentCsv();
      else await reportService.downloadStudentPdf();
    } catch (err: unknown) {
      setError(getErrorDetail(err, 'Could not download report.'));
    } finally {
      setIsExporting(false);
    }
  };

  const submitDispute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!disputeTarget?.id) return;
    setSubmittingDispute(true);
    try {
      await createDispute(disputeTarget.id, disputeReason);
      showToast('Sent to your teacher to check.', 'success');
      setDisputeTarget(null);
      setDisputeReason('');
    } catch (err: unknown) {
      showToast(getErrorDetail(err, 'Could not send dispute.'), 'error');
    } finally {
      setSubmittingDispute(false);
    }
  };

  if (loading) return <PageSkeleton />;

  const records = analytics?.history ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl text-ink">History</h1>
          <p className="text-sm font-semibold text-muted mt-1 tabular-nums">
            {analytics?.present_count ?? 0} of {analytics?.total_classes ?? 0} classes attended ({analytics?.attendance_percentage ?? 0}%)
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap hide-on-print">
          <Button variant="secondary" size="sm" onClick={() => handleExport('csv')} disabled={isExporting || !analytics}>
            <FileText className="w-4 h-4" /> CSV
          </Button>
          <Button variant="secondary" size="sm" onClick={() => handleExport('pdf')} disabled={isExporting || !analytics}>
            <Download className="w-4 h-4" /> PDF
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()} disabled={!analytics}>
            <Printer className="w-4 h-4" /> Print
          </Button>
        </div>
      </div>

      <ErrorMessage message={error} />

      {records.length === 0 ? (
        <div className="bg-surface border-2 border-border-ink rounded-[16px] p-8 text-center">
          <p className="text-sm font-semibold text-muted">
            No classes saved yet. Records appear here after your teacher saves a register.
          </p>
        </div>
      ) : (
        <Table>
          <Thead>
            <Tr>
              <Th>Date</Th>
              <Th>Subject</Th>
              <Th>Status</Th>
              <Th>Marked by</Th>
              <Th className="hide-on-print">Mistake?</Th>
            </Tr>
          </Thead>
          <Tbody>
            {records.map((rec, idx) => (
              <Tr key={`${rec.session_id}-${idx}`}>
                <Td className="tabular-nums">{rec.date}</Td>
                <Td>{rec.subject_name || 'General class'}</Td>
                <Td><StatusBadge status={rec.status} /></Td>
                <Td>{rec.marking_method === 'face_recognition' ? 'Face scan' : 'Teacher'}</Td>
                <Td className="hide-on-print">
                  {rec.status === 'absent' && rec.id ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setDisputeTarget(rec);
                        setDisputeReason('');
                      }}
                    >
                      Raise mistake
                    </Button>
                  ) : (
                    <span className="text-muted text-xs">—</span>
                  )}
                </Td>
              </Tr>
            ))}
          </Tbody>
        </Table>
      )}

      <Modal
        isOpen={Boolean(disputeTarget)}
        onClose={() => setDisputeTarget(null)}
        title="Spot a mistake?"
      >
        <form onSubmit={submitDispute} className="space-y-4">
          <p className="text-sm font-semibold text-muted">
            Tell your teacher why you were marked absent on {disputeTarget?.date}.
          </p>
          <textarea
            value={disputeReason}
            onChange={(e) => setDisputeReason(e.target.value)}
            required
            minLength={5}
            maxLength={500}
            rows={4}
            placeholder="For example: I was sitting near the window and my face was cut off."
            className="w-full p-3 rounded-[12px] border-2 border-border-ink bg-surface text-ink font-semibold text-sm"
          />
          <div className="flex justify-end gap-3">
            <Button type="button" variant="secondary" onClick={() => setDisputeTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={submittingDispute}>
              Send to teacher
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
