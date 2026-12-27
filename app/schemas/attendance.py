"""
Pydantic schemas for attendance session, records, and post-day corrections.
"""
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AttendanceSessionCreate(BaseModel):
    semester: int = Field(..., ge=1, le=10)
    section: str = Field(..., min_length=1, max_length=10)
    subject_id: Optional[int] = Field(None, ge=1)
    period_number: int = Field(default=1, ge=1, le=12)

    @field_validator("section")
    @classmethod
    def norm_section(cls, v: str) -> str:
        s = v.strip().upper()
        if not s:
            raise ValueError("Section cannot be blank")
        return s


class AttendanceSessionResponse(BaseModel):
    id: int
    teacher_id: Optional[int] = None
    department_id: int
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    subject_code: Optional[str] = None
    semester: int
    section: str
    period_number: int = 1
    date: date
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    status: str

    model_config = ConfigDict(from_attributes=True)


class AttendanceRecordResponse(BaseModel):
    id: int
    session_id: int
    student_id: int
    student_usn: Optional[str] = None
    student_name: Optional[str] = None
    subject_id: Optional[int] = None
    status: str
    marking_method: str
    confidence_score: Optional[float] = None
    needs_review: bool = False
    face_opted_out: bool = False
    marked_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AttendanceSessionDetail(AttendanceSessionResponse):
    records: List[AttendanceRecordResponse] = []


class AttendanceRecordUpdate(BaseModel):
    status: str = Field(..., pattern=r"^(present|absent|late|excused)$")


class StudentAttendanceRecord(BaseModel):
    id: Optional[int] = None
    date: date
    status: str
    marking_method: str
    session_id: int
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    period_number: int = 1

    model_config = ConfigDict(from_attributes=True)


class CorrectionRequestCreate(BaseModel):
    attendance_record_id: int = Field(..., ge=1)
    requested_status: str = Field(..., pattern=r"^(present|absent|late|excused)$")
    reason: str = Field(..., min_length=5, max_length=500)


class CorrectionDecision(BaseModel):
    comment: Optional[str] = Field(None, max_length=500)


class CorrectionRequestResponse(BaseModel):
    id: int
    attendance_record_id: int
    session_id: Optional[int] = None
    session_date: Optional[date] = None
    student_name: Optional[str] = None
    student_usn: Optional[str] = None
    current_status: Optional[str] = None
    requested_status: str
    reason: str
    status: str
    review_comment: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
