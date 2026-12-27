import { get, post, patch, del } from '../lib/api-client';
import type {
  Department,
  TeacherResponse,
  TeacherCreate,
  TeacherUpdate,
  TeacherCreationResponse,
  StudentResponse,
  StudentCreate,
  StudentUpdate,
  StudentCreationResponse,
  StudentTransferRequest,
  StudentTransferRecord,
  TeacherAssignment,
} from '../types/api';

export function getHodDepartments(): Promise<Department[]> {
  return get<Department[]>('/hod/departments');
}

export function getTeachers(search?: string): Promise<TeacherResponse[]> {
  const q = search ? `?search=${encodeURIComponent(search)}` : '';
  return get<TeacherResponse[]>(`/hod/teachers${q}`);
}

export function createTeacher(data: TeacherCreate): Promise<TeacherCreationResponse> {
  return post<TeacherCreationResponse>('/hod/teachers', data);
}

export function updateTeacher(id: number, data: TeacherUpdate): Promise<TeacherResponse> {
  return patch<TeacherResponse>(`/hod/teachers/${id}`, data);
}

export function deactivateTeacher(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/hod/teachers/${id}/deactivate`);
}

export function activateTeacher(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/hod/teachers/${id}/activate`);
}

export function resetTeacherPassword(id: number): Promise<{ message: string; temporary_password: string }> {
  return post<{ message: string; temporary_password: string }>(`/hod/teachers/${id}/reset-password`);
}

export function getStudents(params?: { semester?: number; section?: string; usn?: string; search?: string }): Promise<StudentResponse[]> {
  const sp = new URLSearchParams();
  if (params?.semester) sp.append('semester', String(params.semester));
  if (params?.section) sp.append('section', params.section);
  if (params?.usn) sp.append('usn', params.usn);
  if (params?.search) sp.append('search', params.search);
  const query = sp.toString() ? `?${sp.toString()}` : '';
  return get<StudentResponse[]>(`/hod/students${query}`);
}

export function createStudent(data: StudentCreate): Promise<StudentCreationResponse> {
  return post<StudentCreationResponse>('/hod/students', data);
}

export function updateStudent(id: number, data: StudentUpdate): Promise<StudentResponse> {
  return patch<StudentResponse>(`/hod/students/${id}`, data);
}

export function resetStudentPassword(id: number): Promise<{ message: string; temporary_password: string }> {
  return post<{ message: string; temporary_password: string }>(`/hod/students/${id}/reset-password`);
}

export function transferStudent(id: number, data: StudentTransferRequest): Promise<{ message: string; status: string }> {
  return post<{ message: string; status: string }>(`/hod/students/${id}/transfer`, data);
}

export function getTransfers(): Promise<StudentTransferRecord[]> {
  return get<StudentTransferRecord[]>('/hod/transfers');
}

export function approveTransfer(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/hod/transfers/${id}/approve`, {});
}

export function rejectTransfer(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/hod/transfers/${id}/reject`, {});
}

export function removeStudent(id: number): Promise<{ message: string }> {
  return post<{ message: string }>(`/hod/students/${id}/remove`);
}

export function importStudentsCsv(file: File): Promise<{ created: number; errors: { row: number; usn: string; error: string }[] }> {
  const fd = new FormData();
  fd.append('file', file);
  return post('/hod/students/import-csv', fd);
}

export function getAssignments(): Promise<TeacherAssignment[]> {
  return get<TeacherAssignment[]>('/hod/assignments');
}

export function createAssignment(data: { teacher_id: number; subject_id?: number | null; semester: number; section: string }): Promise<TeacherAssignment> {
  return post<TeacherAssignment>('/hod/assignments', data);
}

export function removeAssignment(id: number): Promise<{ message: string }> {
  return del<{ message: string }>(`/hod/assignments/${id}`);
}
