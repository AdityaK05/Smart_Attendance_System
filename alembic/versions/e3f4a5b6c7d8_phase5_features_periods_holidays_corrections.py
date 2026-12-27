"""Phase 5 features: periods, subjects on sessions, late/excused, holidays, corrections

Revision ID: e3f4a5b6c7d8
Revises: d2e3f4a5b6c7
Create Date: 2026-12-27 22:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e3f4a5b6c7d8"
down_revision: Union[str, Sequence[str], None] = "d2e3f4a5b6c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("class_sessions", sa.Column("subject_id", sa.Integer(), nullable=True))
    op.add_column("class_sessions", sa.Column("period_number", sa.Integer(), server_default="1", nullable=False))
    op.create_index("ix_class_sessions_subject_id", "class_sessions", ["subject_id"], unique=False)
    op.create_foreign_key("fk_class_sessions_subject_id", "class_sessions", "subjects", ["subject_id"], ["id"])

    op.add_column("attendance_records", sa.Column("confidence_score", sa.Float(), nullable=True))
    op.add_column(
        "attendance_records",
        sa.Column("needs_review", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TYPE attendancestatus ADD VALUE IF NOT EXISTS 'late';")
        op.execute("ALTER TYPE attendancestatus ADD VALUE IF NOT EXISTS 'excused';")

    op.create_table(
        "holidays",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("date", "department_id", name="uix_holiday_date_dept"),
    )
    op.create_index("ix_holidays_id", "holidays", ["id"], unique=False)
    op.create_index("ix_holidays_department_id", "holidays", ["department_id"], unique=False)
    op.create_index("ix_holidays_date", "holidays", ["date"], unique=False)

    postgresql.ENUM("pending", "approved", "rejected", name="correctionstatus").create(bind, checkfirst=True)
    correction_status = postgresql.ENUM("pending", "approved", "rejected", name="correctionstatus", create_type=False)
    op.create_table(
        "attendance_correction_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("attendance_record_id", sa.Integer(), nullable=False),
        sa.Column("requested_by", sa.Integer(), nullable=True),
        sa.Column("requested_status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("status", correction_status, server_default="pending", nullable=False),
        sa.Column("reviewed_by", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_comment", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["attendance_record_id"], ["attendance_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_attendance_correction_requests_id", "attendance_correction_requests", ["id"], unique=False
    )
    op.create_index(
        "ix_attendance_correction_requests_attendance_record_id",
        "attendance_correction_requests",
        ["attendance_record_id"],
        unique=False,
    )
    op.create_index(
        "ix_attendance_correction_requests_status", "attendance_correction_requests", ["status"], unique=False
    )


def downgrade() -> None:
    op.drop_table("attendance_correction_requests")
    sa.Enum(name="correctionstatus").drop(op.get_bind(), checkfirst=True)
    op.drop_table("holidays")
    op.drop_column("attendance_records", "needs_review")
    op.drop_column("attendance_records", "confidence_score")
    op.drop_constraint("fk_class_sessions_subject_id", "class_sessions", type_="foreignkey")
    op.drop_index("ix_class_sessions_subject_id", table_name="class_sessions")
    op.drop_column("class_sessions", "period_number")
    op.drop_column("class_sessions", "subject_id")
