"""
Biometric retention cleanup job.
Deactivates/deletes face embeddings older than FACE_RETENTION_DAYS or belonging to removed students.
Run on a schedule (cron / systemd timer / CI job):
  python -m app.scripts.retention_cleanup
"""
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.face import FaceEmbedding
from app.models.student import StudentProfile, StudentStatus


def run_retention_cleanup(retention_days: int | None = None) -> dict:
    days = retention_days if retention_days is not None else settings.FACE_RETENTION_DAYS
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    db = SessionLocal()
    try:
        # Delete embeddings for removed students
        removed_ids = [
            s.id for s in db.query(StudentProfile.id).filter(StudentProfile.status == StudentStatus.removed).all()
        ]
        removed_deleted = 0
        if removed_ids:
            removed_deleted = (
                db.query(FaceEmbedding).filter(FaceEmbedding.student_id.in_(removed_ids)).delete(synchronize_session=False)
            )

        # Delete stale inactive embeddings past retention cutoff
        stale_deleted = (
            db.query(FaceEmbedding)
            .filter(FaceEmbedding.is_active == False, FaceEmbedding.updated_at < cutoff)
            .delete(synchronize_session=False)
        )

        db.commit()
        summary = {"removed_student_embeddings_deleted": removed_deleted, "stale_embeddings_deleted": stale_deleted}
        print(f"Retention cleanup complete: {summary}")
        return summary
    finally:
        db.close()


if __name__ == "__main__":
    run_retention_cleanup()
