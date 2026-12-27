import { Badge } from './Badge';

export function StatusBadge({
  status,
  activeLabel = 'Active',
  inactiveLabel = 'Inactive',
}: {
  status: boolean | string;
  activeLabel?: string;
  inactiveLabel?: string;
}) {
  if (typeof status === 'boolean') {
    return status ? <Badge variant="success">{activeLabel}</Badge> : <Badge variant="danger">{inactiveLabel}</Badge>;
  }
  const s = status.toLowerCase();
  if (s === 'active' || s === 'approved' || s === 'present') return <Badge variant="success">{status.charAt(0).toUpperCase() + status.slice(1)}</Badge>;
  if (s === 'pending' || s === 'late' || s === 'please check') return <Badge variant="warning">{status.charAt(0).toUpperCase() + status.slice(1)}</Badge>;
  if (s === 'removed' || s === 'rejected' || s === 'absent') return <Badge variant="danger">{status.charAt(0).toUpperCase() + status.slice(1)}</Badge>;
  if (s === 'excused' || s === 'submitted') return <Badge variant="info">{status.charAt(0).toUpperCase() + status.slice(1)}</Badge>;
  return <Badge>{status}</Badge>;
}
