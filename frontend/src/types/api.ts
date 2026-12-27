/* ── Auth ── */

export interface LoginResponse {
  access_token: string;
  token_type: string;
  role: string;
  requires_password_change: boolean;
  user_id: number;
  csrf_token?: string;
}

export interface UserMe {
  id: number;
  email: string;
  full_name?: string | null;
  role: 'primary_admin' | 'hod' | 'teacher' | 'student';
  department_id: number | null;
  department_name?: string | null;
  is_active: boolean;
  must_change_password: boolean;
}

/* ── Department ── */

export interface Department {
  id: number;
  name: string;
  code: string;
  created_at: string;
  updated_at: string | null;
}

export interface DepartmentCreate {
  name: string;
  code: string;
}

export interface DepartmentUpdate {
  name?: string;
  code?: string;
}

/* ── HOD ── */

export interface HODResponse {
  id: number;
  email: string;
  is_active: boolean;
  department_id: number;
  department_name?: string | null;
  name: string | null;
  created_at: string;
}

export interface HODCreate {
  email: string;
  name: string;
  department_id: number;
}

export interface HODUpdate {
  name?: string;
  email?: string;
  department_id?: number;
  is_active?: boolean;
}

export interface HODCreationResponse {
  hod: HODResponse;
  temporary_password: string;
}

/* ── Teacher ── */

export interface TeacherProfileData {
  id?: number;
  employee_id: string;
  name: string;
}

export interface TeacherResponse {
  id: number;
  is_active: boolean;
  department_id: number;
  profile: TeacherProfileData | null;
  created_at: string;
}

export interface TeacherCreate {
  employee_id: string;
  name: string;
}

export interface TeacherUpdate {
  name?: string;
  employee_id?: string;
  is_active?: boolean;
}

export interface TeacherCreationResponse {
  teacher: TeacherResponse;
  temporary_password: string;
}

export interface TeacherAssignment {
  id: number;
  teacher_id?: number;
  teacher_name?: string | null;
  department_id?: number;
  subject_id: number | null;
  subject_name: string | null;
  subject_code: string | null;
  semester: number;
  section: string;
  is_active?: boolean;
}

/* ── Student ── */

export interface StudentProfileData {
  id?: number;
  usn: string;
  current_semester: number;
  current_section: string;
  status: 'active' | 'removed';
  name: string;
  face_opted_out?: boolean;
  biometric_consent_version?: string | null;
}

export interface StudentResponse {
  id: number;
  is_active: boolean;
  department_id: number;
  profile: StudentProfileData | null;
  created_at: string;
}

export interface StudentCreate {
  usn: string;
  name: string;
  initial_password?: string;
  generate_demo_password?: boolean;
  current_semester: number;
  current_section: string;
}

export interface StudentCreationResponse {
  student: StudentResponse;
  temporary_password?: string;
}

export interface StudentUpdate {
  name?: string;
  current_semester?: number;
  current_section?: string;
}

export interface StudentTransferRequest {
  to_department_id: number;
  to_semester: number;
  to_section: string;
  reason?: string;
}

export interface StudentTransferRecord {
  id: number;
  student_id: number;
  student_name: string | null;
  student_usn: string | null;
  from_department_id: number;
  to_department_id: number;
  from_semester: number;
  to_semester: number;
  from_section: string;
  to_section: string;
  status: 'pending' | 'approved' | 'rejected';
  reason: string | null;
  decision_comment: string | null;
  transferred_at: string;
  decided_at: string | null;
}

/* ── Face Recognition ── */

export interface FaceRegistrationResponse {
  success: boolean;
  face_registered: boolean;
  message: string;
  good_frames_used?: number;
  liveness_note?: string;
}

export interface FaceStatusResponse {
  face_registered: boolean;
  consent_version: string | null;
  required_consent_version: string;
  consented_at: string | null;
  face_opted_out: boolean;
  pending_reregistration_request: boolean;
  reregistration_approved: boolean;
}

export interface ReRegistrationRequestItem {
  id: number;
  student_id: number;
  student_name: string | null;
  student_usn: string | null;
  reason: string | null;
  status: 'pending' | 'approved' | 'rejected';
  review_comment: string | null;
  created_at: string;
  reviewed_at: string | null;
}

export interface RecognizedFace {
  bbox: number[];
  student_id: number | null;
  usn: string | null;
  name: string | null;
  match_score: number | null;
  recognized: boolean;
  needs_review?: boolean;
  reason: string;
}

export interface RecognitionTestResponse {
  faces: RecognizedFace[];
}

/* ── Attendance ── */

export type AttendanceStatusType = 'present' | 'absent' | 'late' | 'excused';

export interface AttendanceSessionCreate {
  semester: number;
  section: string;
  subject_id?: number | null;
  period_number?: number;
}

export interface AttendanceSession {
  id: number;
  teacher_id: number | null;
  department_id: number;
  subject_id: number | null;
  subject_name?: string | null;
  subject_code?: string | null;
  semester: number;
  section: string;
  period_number: number;
  date: string;
  started_at: string | null;
  submitted_at: string | null;
  status: 'active' | 'submitted';
}

export interface AttendanceRecord {
  id: number;
  session_id: number;
  student_id: number;
  student_usn: string | null;
  student_name: string | null;
  subject_id: number | null;
  status: AttendanceStatusType;
  marking_method: 'manual' | 'face_recognition';
  confidence_score?: number | null;
  needs_review?: boolean;
  face_opted_out?: boolean;
  marked_at: string | null;
}

export interface AttendanceSessionDetail extends AttendanceSession {
  records: AttendanceRecord[];
}

export interface AttendanceRecordUpdate {
  status: AttendanceStatusType;
}

export interface StudentAttendanceRecord {
  id?: number;
  date: string;
  status: AttendanceStatusType;
  marking_method: 'manual' | 'face_recognition';
  session_id: number;
  subject_id?: number | null;
  subject_name?: string | null;
  period_number?: number;
}

export interface FaceOverlayItem {
  student_id: number | null;
  usn: string | null;
  name: string | null;
  score: number | null;
  bbox: number[];
  status: 'recognized' | 'uncertain' | 'unknown';
  reason: string;
}

export interface RecognizeFrameResponse {
  recognized: FaceOverlayItem[];
  uncertain?: FaceOverlayItem[];
  faces?: FaceOverlayItem[];
  unknown_count: number;
  error?: string;
  liveness_note?: string;
}

/* ── Analytics ── */

export interface StudentAttendanceStats {
  student_id: number;
  usn: string;
  name: string;
  total_classes: number;
  present_count: number;
  absent_count: number;
  late_count?: number;
  excused_count?: number;
  attendance_percentage: number;
}

export interface TrendData {
  date: string;
  present_count: number;
  absent_count: number;
}

export interface SubjectAttendanceSummary {
  subject_id: number | null;
  subject_name: string;
  subject_code: string | null;
  total_classes: number;
  present_count: number;
  absent_count: number;
  attendance_percentage: number;
  can_miss: number;
  must_attend: number;
}

export interface StudentTrendData {
  id?: number;
  date: string;
  status: AttendanceStatusType;
  marking_method?: string;
  session_id: number;
  subject_id?: number | null;
  subject_name?: string | null;
  period_number?: number;
}

export interface StudentAnalyticsResponse {
  student_name?: string | null;
  usn?: string | null;
  semester?: number | null;
  section?: string | null;
  total_classes: number;
  present_count: number;
  absent_count: number;
  late_count?: number;
  excused_count?: number;
  attendance_percentage: number;
  can_miss: number;
  must_attend: number;
  subject_breakdown: SubjectAttendanceSummary[];
  history: StudentTrendData[];
}

export interface TeacherAnalyticsResponse {
  total_sessions: number;
  total_records: number;
  present_count: number;
  absent_count: number;
  attendance_percentage: number;
  student_stats: StudentAttendanceStats[];
  trend: TrendData[];
}

export interface SectionStats {
  semester: number;
  section: string;
  total_classes: number;
  present_count: number;
  absent_count: number;
  attendance_percentage: number;
}

export interface HodAnalyticsResponse {
  total_sessions: number;
  total_records: number;
  present_count: number;
  absent_count: number;
  attendance_percentage: number;
  section_stats: SectionStats[];
  student_stats: StudentAttendanceStats[];
  trend: TrendData[];
}

export interface DepartmentStats {
  department_id: number;
  department_name: string;
  total_sessions: number;
  present_count: number;
  absent_count: number;
  attendance_percentage: number;
}

export interface AdminAnalyticsResponse {
  total_departments_active: number;
  total_sessions: number;
  total_records: number;
  present_count: number;
  absent_count: number;
  attendance_percentage: number;
  department_stats: DepartmentStats[];
  trend: TrendData[];
}

/* ── Academics & Operations ── */

export interface SubjectItem {
  id: number;
  name: string;
  code: string;
  semester: number;
  department_id: number;
  is_active: boolean;
}

export interface HolidayItem {
  id: number;
  date: string;
  name: string;
  description: string | null;
  department_id: number | null;
}

export interface DisputeItem {
  id: number;
  attendance_record_id: number;
  session_date: string;
  subject_name: string;
  student_name: string | null;
  student_usn: string | null;
  reason: string;
  status: 'pending' | 'approved' | 'rejected';
  resolution_comment: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface NotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  actor_email: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  old_value: string | null;
  new_value: string | null;
  reason: string | null;
  created_at: string;
}

export interface ApiError {
  status?: number;
  detail: string;
}

export function getErrorDetail(err: unknown, fallback: string): string {
  if (err && typeof err === 'object' && 'detail' in err && typeof (err as { detail: unknown }).detail === 'string') {
    return (err as { detail: string }).detail;
  }
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}
