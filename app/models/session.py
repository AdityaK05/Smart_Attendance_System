import enum

from sqlalchemy import Column, Date, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from .base import Base, TimestampMixin


class SessionStatus(str, enum.Enum):
    active = "active"
    submitted = "submitted"


class ClassSession(TimestampMixin, Base):
    __tablename__ = "class_sessions"

    id = Column(Integer, primary_key=True, index=True)

    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True, index=True)
    semester = Column(Integer, nullable=False, index=True)
    section = Column(String(10), nullable=False, index=True)
    period_number = Column(Integer, default=1, nullable=False)

    timetable_id = Column(Integer, ForeignKey("timetables.id"), nullable=True, index=True)

    date = Column(Date, nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(Enum(SessionStatus), default=SessionStatus.active, nullable=False)

    teacher = relationship("User")
    department = relationship("Department")
    subject = relationship("Subject")
    timetable = relationship("Timetable", back_populates="sessions")
    attendance_records = relationship("AttendanceRecord", back_populates="session")
