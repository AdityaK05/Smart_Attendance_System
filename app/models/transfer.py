import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship

from .base import Base, TimestampMixin


class TransferStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class StudentTransfer(TimestampMixin, Base):
    __tablename__ = "student_transfers"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("student_profiles.id"), nullable=False, index=True)
    from_department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    to_department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    from_semester = Column(Integer, nullable=False)
    to_semester = Column(Integer, nullable=False)
    from_section = Column(String(10), nullable=False)
    to_section = Column(String(10), nullable=False)
    transferred_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    transferred_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason = Column(String(500), nullable=True)

    status = Column(Enum(TransferStatus), default=TransferStatus.pending, nullable=False, index=True)
    approved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    decision_comment = Column(String(500), nullable=True)

    student = relationship("StudentProfile", back_populates="transfers")
    from_department = relationship("Department", foreign_keys=[from_department_id])
    to_department = relationship("Department", foreign_keys=[to_department_id])
    transferring_user = relationship("User", foreign_keys=[transferred_by])
    approving_user = relationship("User", foreign_keys=[approved_by])
