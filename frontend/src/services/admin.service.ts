import { get, post, patch, del } from '../lib/api-client';
import type {
  Department,
  DepartmentCreate,
  DepartmentUpdate,
  HODResponse,
  HODCreate,
  HODUpdate,
  HODCreationResponse,
  AuditLogItem,
} from '../types/api';

export function getDepartments(search?: string): Promise<Department[]> {
  const q = search ? `?search=${encodeURIComponent(search)}` : '';
  return get<Department[]>(`/admin/departments${q}`);
}

export function createDepartment(data: DepartmentCreate): Promise<Department> {
  return post<Department>('/admin/departments', data);
}

export function updateDepartment(id: number, data: DepartmentUpdate): Promise<Department> {
  return patch<Department>(`/admin/departments/${id}`, data);
}

export function getHods(search?: string): Promise<HODResponse[]> {
  const q = search ? `?search=${encodeURIComponent(search)}` : '';
  return get<HODResponse[]>(`/admin/hods${q}`);
}

export function createHod(data: HODCreate): Promise<HODCreationResponse> {
  return post<HODCreationResponse>('/admin/hods', data);
}

export function updateHod(id: number, data: HODUpdate): Promise<HODResponse> {
  return patch<HODResponse>(`/admin/hods/${id}`, data);
}

export function deactivateHod(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/admin/hods/${id}/deactivate`);
}

export function activateHod(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/admin/hods/${id}/activate`);
}

export function resetHodPassword(id: number): Promise<{ message: string; temporary_password: string }> {
  return post<{ message: string; temporary_password: string }>(`/admin/hods/${id}/reset-password`);
}

export function removeHod(id: number): Promise<{ message: string }> {
  return del<{ message: string }>(`/admin/hods/${id}`);
}

export function getAuditLogs(params?: { action?: string; entity_type?: string; limit?: number }): Promise<{ total: number; items: AuditLogItem[] }> {
  const sp = new URLSearchParams();
  if (params?.action) sp.append('action', params.action);
  if (params?.entity_type) sp.append('entity_type', params.entity_type);
  if (params?.limit) sp.append('limit', String(params.limit));
  const qs = sp.toString() ? `?${sp.toString()}` : '';
  return get<{ total: number; items: AuditLogItem[] }>(`/admin/audit-logs${qs}`);
}
