import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from .base import Base, TimestampMixin


class CorrectionStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class AttendanceCorrectionRequest(TimestampMixin, Base):
    """Post-day attendance correction requiring HOD approval with reason and audit log."""
    __tablename__ = "attendance_correction_requests"

    id = Column(Integer, primary_key=True, index=True)
    attendance_record_id = Column(
        Integer, ForeignKey("attendance_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    requested_status = Column(String(20), nullable=False)  # present | absent | late | excused
    reason = Column(String(500), nullable=False)
    status = Column(Enum(CorrectionStatus), default=CorrectionStatus.pending, nullable=False, index=True)
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_comment = Column(String(500), nullable=True)

    attendance_record = relationship("AttendanceRecord")
    requester = relationship("User", foreign_keys=[requested_by])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
