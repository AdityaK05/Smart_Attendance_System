import { get, post, del } from '../lib/api-client';
import type { DisputeItem, HolidayItem, NotificationItem, SubjectItem } from '../types/api';

export function getSubjects(semester?: number): Promise<SubjectItem[]> {
  const q = semester ? `?semester=${semester}` : '';
  return get<SubjectItem[]>(`/subjects${q}`);
}

export function createSubject(body: { name: string; code: string; semester: number }): Promise<SubjectItem> {
  return post<SubjectItem>('/subjects', body);
}

export function deleteSubject(id: number): Promise<{ message: string }> {
  return del<{ message: string }>(`/subjects/${id}`);
}

export function getHolidays(): Promise<HolidayItem[]> {
  return get<HolidayItem[]>('/holidays');
}

export function createHoliday(body: { date: string; name: string; description?: string }): Promise<HolidayItem> {
  return post<HolidayItem>('/holidays', body);
}

export function deleteHoliday(id: number): Promise<{ message: string }> {
  return del<{ message: string }>(`/holidays/${id}`);
}

export function getDisputes(): Promise<DisputeItem[]> {
  return get<DisputeItem[]>('/disputes');
}

export function createDispute(attendanceRecordId: number, reason: string): Promise<{ id: number; status: string }> {
  return post('/disputes', { attendance_record_id: attendanceRecordId, reason });
}

export function resolveDispute(id: number, status: 'approved' | 'rejected', comment?: string): Promise<{ message: string }> {
  return post(`/disputes/${id}/resolve`, { status, comment });
}

export function getNotifications(): Promise<NotificationItem[]> {
  return get<NotificationItem[]>('/notifications');
}

export function markAllNotificationsRead(): Promise<{ message: string }> {
  return post('/notifications/read-all');
}
