"""Phase 3 face trust: consent fields, re-registration requests, pgvector HNSW index

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-12-27 22:25:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d2e3f4a5b6c7"
down_revision: Union[str, Sequence[str], None] = "c1d2e3f4a5b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("student_profiles", sa.Column("biometric_consent_version", sa.String(length=20), nullable=True))
    op.add_column("student_profiles", sa.Column("biometric_consented_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "student_profiles",
        sa.Column("face_opted_out", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )

    postgresql.ENUM("pending", "approved", "rejected", name="reregistrationstatus").create(op.get_bind(), checkfirst=True)
    rereg_status = postgresql.ENUM("pending", "approved", "rejected", name="reregistrationstatus", create_type=False)
    op.create_table(
        "face_reregistration_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("status", rereg_status, server_default="pending", nullable=False),
        sa.Column("reviewed_by", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_comment", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_face_reregistration_requests_id", "face_reregistration_requests", ["id"], unique=False)
    op.create_index(
        "ix_face_reregistration_requests_student_id", "face_reregistration_requests", ["student_id"], unique=False
    )
    op.create_index(
        "ix_face_reregistration_requests_status", "face_reregistration_requests", ["status"], unique=False
    )

    # Create pgvector HNSW index for fast cosine similarity search (PostgreSQL only)
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_face_embeddings_embedding_hnsw "
            "ON face_embeddings USING hnsw (embedding vector_cosine_ops);"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_face_embeddings_embedding_hnsw;")
    op.drop_table("face_reregistration_requests")
    sa.Enum(name="reregistrationstatus").drop(op.get_bind(), checkfirst=True)
    op.drop_column("student_profiles", "face_opted_out")
    op.drop_column("student_profiles", "biometric_consented_at")
    op.drop_column("student_profiles", "biometric_consent_version")
