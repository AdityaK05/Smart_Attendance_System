from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class StudentAttendanceStats(BaseModel):
    student_id: int
    usn: str
    name: str
    total_classes: int
    present_count: int
    absent_count: int
    late_count: int = 0
    excused_count: int = 0
    attendance_percentage: float


class TrendData(BaseModel):
    date: date
    present_count: int
    absent_count: int


class SubjectAttendanceSummary(BaseModel):
    subject_id: Optional[int] = None
    subject_name: str
    subject_code: Optional[str] = None
    total_classes: int
    present_count: int
    absent_count: int
    attendance_percentage: float
    can_miss: int
    must_attend: int


class StudentTrendData(BaseModel):
    id: Optional[int] = None
    date: date
    status: str
    marking_method: Optional[str] = None
    session_id: int
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    period_number: int = 1


class StudentAnalyticsResponse(BaseModel):
    student_name: Optional[str] = None
    usn: Optional[str] = None
    semester: Optional[int] = None
    section: Optional[str] = None
    total_classes: int
    present_count: int
    absent_count: int
    late_count: int = 0
    excused_count: int = 0
    attendance_percentage: float
    can_miss: int = 0
    must_attend: int = 0
    subject_breakdown: List[SubjectAttendanceSummary] = []
    history: List[StudentTrendData]


class TeacherAnalyticsResponse(BaseModel):
    total_sessions: int
    total_records: int
    present_count: int
    absent_count: int
    attendance_percentage: float
    student_stats: List[StudentAttendanceStats]
    trend: List[TrendData]


class SectionStats(BaseModel):
    semester: int
    section: str
    total_classes: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class HodAnalyticsResponse(BaseModel):
    total_sessions: int
    total_records: int
    present_count: int
    absent_count: int
    attendance_percentage: float
    section_stats: List[SectionStats]
    student_stats: List[StudentAttendanceStats]
    trend: List[TrendData]


class DepartmentStats(BaseModel):
    department_id: int
    department_name: str
    total_sessions: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class AdminAnalyticsResponse(BaseModel):
    total_departments_active: int
    total_sessions: int
    total_records: int
    present_count: int
    absent_count: int
    attendance_percentage: float
    department_stats: List[DepartmentStats]
    trend: List[TrendData]
