from sqlalchemy import Column, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from .base import Base, TimestampMixin


class Holiday(TimestampMixin, Base):
    __tablename__ = "holidays"

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)  # NULL = college-wide
    date = Column(Date, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    description = Column(String(500), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    department = relationship("Department")
    creator = relationship("User")

    __table_args__ = (
        UniqueConstraint("date", "department_id", name="uix_holiday_date_dept"),
    )
