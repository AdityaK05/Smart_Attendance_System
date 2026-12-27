"""Phase 2 security: token_version, refresh_tokens, transfer approval, teacher_assignments

Revision ID: c1d2e3f4a5b6
Revises: dc6ba12d3d3c
Create Date: 2026-12-27 22:20:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c1d2e3f4a5b6"
down_revision: Union[str, Sequence[str], None] = "dc6ba12d3d3c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # users.token_version for immediate access-token revocation
    op.add_column("users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))

    # refresh_tokens table
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("family_id", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_hash", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_refresh_tokens_id", "refresh_tokens", ["id"], unique=False)
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], unique=False)
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True)
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"], unique=False)

    # student_transfers approval workflow
    postgresql.ENUM("pending", "approved", "rejected", name="transferstatus").create(op.get_bind(), checkfirst=True)
    transfer_status = postgresql.ENUM("pending", "approved", "rejected", name="transferstatus", create_type=False)
    op.add_column(
        "student_transfers",
        sa.Column("status", transfer_status, server_default="approved", nullable=False),
    )
    op.add_column("student_transfers", sa.Column("approved_by", sa.Integer(), nullable=True))
    op.add_column("student_transfers", sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("student_transfers", sa.Column("decision_comment", sa.String(length=500), nullable=True))
    op.create_index("ix_student_transfers_status", "student_transfers", ["status"], unique=False)
    op.create_foreign_key(
        "fk_student_transfers_approved_by_users",
        "student_transfers",
        "users",
        ["approved_by"],
        ["id"],
        ondelete="SET NULL",
    )
    # Default new transfers to pending going forward
    op.alter_column("student_transfers", "status", server_default="pending")

    # teacher_assignments table
    op.create_table(
        "teacher_assignments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("semester", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(length=10), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"]),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("teacher_id", "subject_id", "semester", "section", name="uix_teacher_class_assignment"),
    )
    op.create_index("ix_teacher_assignments_id", "teacher_assignments", ["id"], unique=False)
    op.create_index("ix_teacher_assignments_teacher_id", "teacher_assignments", ["teacher_id"], unique=False)
    op.create_index("ix_teacher_assignments_department_id", "teacher_assignments", ["department_id"], unique=False)
    op.create_index("ix_teacher_assignments_subject_id", "teacher_assignments", ["subject_id"], unique=False)
    op.create_index("ix_teacher_assignments_semester", "teacher_assignments", ["semester"], unique=False)
    op.create_index("ix_teacher_assignments_section", "teacher_assignments", ["section"], unique=False)


def downgrade() -> None:
    op.drop_table("teacher_assignments")
    op.drop_constraint("fk_student_transfers_approved_by_users", "student_transfers", type_="foreignkey")
    op.drop_index("ix_student_transfers_status", table_name="student_transfers")
    op.drop_column("student_transfers", "decision_comment")
    op.drop_column("student_transfers", "decided_at")
    op.drop_column("student_transfers", "approved_by")
    op.drop_column("student_transfers", "status")
    sa.Enum(name="transferstatus").drop(op.get_bind(), checkfirst=True)
    op.drop_table("refresh_tokens")
    op.drop_column("users", "token_version")
