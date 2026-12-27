"""
Attendance Session & Recognition API.

Features:
- Teacher assignment check (if assignments exist for a teacher, restricts them to assigned classes/subjects)
- Multiple periods & subjects per day
- Hardened recognize-frame (rate limit, strict image validation, generic errors,
  active embeddings & active students only, pgvector cosine search on PostgreSQL,
  one-to-one matching, "please check" uncertain band, face bboxes/names returned, off-event-loop)
- Late & excused statuses
- Undo / manual override
- Post-day HOD-approved correction workflow
- Shortage alert notifications on submit
- Zero N+1 queries (eager loading throughout)
"""
import logging
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_role
from app.core.rate_limit import RateLimiter
from app.models.attendance import AttendanceRecord, AttendanceStatus, MarkingMethod
from app.models.correction import AttendanceCorrectionRequest, CorrectionStatus
from app.models.face import FaceEmbedding
from app.models.session import ClassSession, SessionStatus
from app.models.student import StudentProfile, StudentStatus
from app.models.subject import Subject
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.attendance import (
    AttendanceRecordResponse,
    AttendanceRecordUpdate,
    AttendanceSessionCreate,
    AttendanceSessionDetail,
    AttendanceSessionResponse,
    CorrectionDecision,
    CorrectionRequestCreate,
    CorrectionRequestResponse,
    StudentAttendanceRecord,
)
from app.services.analytics_service import analytics_service
from app.services.audit import log_audit
from app.services.face_service import (
    LIVENESS_LIMITATION_NOTE,
    FaceRecognitionError,
    face_service,
    match_faces_one_to_one,
    validate_uploaded_image,
)
from app.utils.timezone import get_current_date, get_current_datetime, is_attendance_date_modifiable

logger = logging.getLogger(__name__)

recognize_frame_limiter = RateLimiter(max_requests=30, window_seconds=60, namespace="recognize_frame")

router = APIRouter(prefix="/attendance", tags=["attendance"])


def _build_record_response(record: AttendanceRecord) -> AttendanceRecordResponse:
    return AttendanceRecordResponse(
        id=record.id,
        session_id=record.session_id,
        student_id=record.student_id,
        student_usn=record.student.usn if record.student else None,
        student_name=record.student.name if record.student else None,
        subject_id=record.subject_id,
        status=record.status.value,
        marking_method=record.marking_method.value,
        confidence_score=record.confidence_score,
        needs_review=bool(record.needs_review),
        face_opted_out=bool(record.student.face_opted_out) if record.student else False,
        marked_at=record.marked_at,
    )


def _build_session_response(s: ClassSession) -> AttendanceSessionResponse:
    return AttendanceSessionResponse(
        id=s.id,
        teacher_id=s.teacher_id,
        department_id=s.department_id,
        subject_id=s.subject_id,
        subject_name=s.subject.name if s.subject else None,
        subject_code=s.subject.code if s.subject else None,
        semester=s.semester,
        section=s.section,
        period_number=s.period_number or 1,
        date=s.date,
        started_at=s.started_at,
        submitted_at=s.submitted_at,
        status=s.status.value,
    )


def _get_session_or_404(session_id: int, db: Session) -> ClassSession:
    session = (
        db.query(ClassSession)
        .options(joinedload(ClassSession.subject))
        .filter(ClassSession.id == session_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance session not found")
    return session


def _verify_session_ownership(session: ClassSession, user: User):
    if session.teacher_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this attendance session")


def _verify_modifiable(session: ClassSession):
    if not is_attendance_date_modifiable(session.date):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Attendance for this date can no longer be modified. Submit a correction request for HOD approval.",
        )


def _verify_teacher_assignment(db: Session, teacher: User, body: AttendanceSessionCreate) -> None:
    """
    If teacher assignments exist in the database for this teacher, enforce that they can
    only open sessions for their assigned class/subject context.
    """
    has_any = (
        db.query(TeacherAssignment.id)
        .filter(TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.is_active == True)
        .first()
    )
    if not has_any:
        return

    q = db.query(TeacherAssignment).filter(
        TeacherAssignment.teacher_id == teacher.id,
        TeacherAssignment.semester == body.semester,
        TeacherAssignment.section == body.section,
        TeacherAssignment.is_active == True,
    )
    if body.subject_id is not None:
        q = q.filter(
            (TeacherAssignment.subject_id == body.subject_id) | (TeacherAssignment.subject_id.is_(None))
        )
    if not q.first():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this class or subject.",
        )


def _query_candidates_similarity(
    db: Session,
    query_embedding: List[float],
    allowed_student_ids: List[int],
) -> dict[int, float]:
    """
    Uses pgvector cosine distance (<=>) when running on PostgreSQL so the HNSW index is leveraged.
    Falls back to Python cosine similarity on non-PostgreSQL dialects (e.g., unit tests).
    """
    if not allowed_student_ids:
        return {}

    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        distance_expr = FaceEmbedding.embedding.cosine_distance(query_embedding).label("distance")
        rows = (
            db.query(FaceEmbedding.student_id, distance_expr)
            .join(StudentProfile, StudentProfile.id == FaceEmbedding.student_id)
            .join(User, User.id == StudentProfile.user_id)
            .filter(
                FaceEmbedding.student_id.in_(allowed_student_ids),
                FaceEmbedding.is_active == True,
                StudentProfile.status == StudentStatus.active,
                StudentProfile.face_opted_out == False,
                User.is_active == True,
            )
            .order_by(distance_expr)
            .limit(min(len(allowed_student_ids), 25))
            .all()
        )
        return {int(sid): float(1.0 - float(dist)) for sid, dist in rows if dist is not None}

    # Fallback for SQLite unit tests
    regs = (
        db.query(FaceEmbedding)
        .join(StudentProfile, StudentProfile.id == FaceEmbedding.student_id)
        .join(User, User.id == StudentProfile.user_id)
        .filter(
            FaceEmbedding.student_id.in_(allowed_student_ids),
            FaceEmbedding.is_active == True,
            StudentProfile.status == StudentStatus.active,
            StudentProfile.face_opted_out == False,
            User.is_active == True,
        )
        .all()
    )
    scores: dict[int, float] = {}
    for reg in regs:
        emb = reg.embedding.tolist() if hasattr(reg.embedding, "tolist") else reg.embedding
        scores[reg.student_id] = face_service.compute_similarity(query_embedding, emb)
    return scores


# ══════════════════════════════════════════════════
# TEACHER ENDPOINTS
# ══════════════════════════════════════════════════

@router.get("/my-assignments")
def get_my_assignments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    rows = (
        db.query(TeacherAssignment)
        .options(joinedload(TeacherAssignment.subject))
        .filter(TeacherAssignment.teacher_id == current_user.id, TeacherAssignment.is_active == True)
        .all()
    )
    return [
        {
            "id": a.id,
            "semester": a.semester,
            "section": a.section,
            "subject_id": a.subject_id,
            "subject_name": a.subject.name if a.subject else None,
            "subject_code": a.subject.code if a.subject else None,
        }
        for a in rows
    ]


@router.post("/sessions", response_model=AttendanceSessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    body: AttendanceSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    today = get_current_date()
    now = get_current_datetime()

    _verify_teacher_assignment(db, current_user, body)

    if body.subject_id is not None:
        subject = db.query(Subject).filter(
            Subject.id == body.subject_id, Subject.department_id == current_user.department_id
        ).first()
        if not subject:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found in your department")

    # Prevent duplicate session for same teacher + semester + section + period + subject + date
    existing = db.query(ClassSession).filter(
        ClassSession.teacher_id == current_user.id,
        ClassSession.semester == body.semester,
        ClassSession.section == body.section,
        ClassSession.period_number == body.period_number,
        ClassSession.subject_id == body.subject_id,
        ClassSession.date == today,
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An attendance session for this class and period already exists today",
        )

    session = ClassSession(
        teacher_id=current_user.id,
        department_id=current_user.department_id,
        subject_id=body.subject_id,
        semester=body.semester,
        section=body.section,
        period_number=body.period_number,
        date=today,
        started_at=now,
        status=SessionStatus.active,
    )
    db.add(session)
    db.flush()

    students = (
        db.query(StudentProfile)
        .join(User, User.id == StudentProfile.user_id)
        .filter(
            User.department_id == current_user.department_id,
            User.is_active == True,
            StudentProfile.current_semester == body.semester,
            StudentProfile.current_section == body.section,
            StudentProfile.status == StudentStatus.active,
        )
        .all()
    )

    for student in students:
        db.add(
            AttendanceRecord(
                session_id=session.id,
                student_id=student.id,
                subject_id=body.subject_id,
                status=AttendanceStatus.absent,
                marking_method=MarkingMethod.manual,
                marked_at=now,
            )
        )

    log_audit(
        db,
        current_user.id,
        "session_created",
        "ClassSession",
        str(session.id),
        new_value={
            "date": str(today),
            "sem": body.semester,
            "sec": body.section,
            "period": body.period_number,
            "subject_id": body.subject_id,
        },
    )
    db.commit()
    session = _get_session_or_404(session.id, db)
    return _build_session_response(session)


@router.get("/sessions/today", response_model=List[AttendanceSessionResponse])
def get_today_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    today = get_current_date()
    sessions = (
        db.query(ClassSession)
        .options(joinedload(ClassSession.subject))
        .filter(ClassSession.teacher_id == current_user.id, ClassSession.date == today)
        .order_by(ClassSession.period_number, ClassSession.id)
        .all()
    )
    return [_build_session_response(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=AttendanceSessionDetail)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    session = _get_session_or_404(session_id, db)
    _verify_session_ownership(session, current_user)

    records = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.student))
        .filter(AttendanceRecord.session_id == session.id)
        .all()
    )
    records.sort(key=lambda r: (r.student.name.lower() if r.student and r.student.name else ""))

    base = _build_session_response(session)
    return AttendanceSessionDetail(
        **base.model_dump(),
        records=[_build_record_response(r) for r in records],
    )


@router.post("/sessions/{session_id}/recognize-frame")
async def recognize_frame(
    session_id: int,
    request: Request,
    frame: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    recognize_frame_limiter(request, account_id=str(current_user.id))

    session = _get_session_or_404(session_id, db)
    _verify_session_ownership(session, current_user)
    _verify_modifiable(session)

    image_bytes = await validate_uploaded_image(frame)

    try:
        detected_faces = await face_service.detect_and_embed_faces_async(image_bytes)
    except FaceRecognitionError:
        return {
            "recognized": [],
            "uncertain": [],
            "faces": [],
            "unknown_count": 0,
            "error": "Could not analyze image. Please retake with clear lighting.",
        }
    except Exception as exc:
        logger.error(f"Unexpected recognition error: {type(exc).__name__}")
        raise HTTPException(status_code=500, detail="Face recognition failed. Please try again.")

    now = get_current_datetime()

    # Single query loads all records + student profiles for this session (zero N+1)
    records = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.student))
        .filter(AttendanceRecord.session_id == session.id)
        .all()
    )
    record_by_student = {r.student_id: r for r in records}
    session_student_ids = list(record_by_student.keys())

    usable_faces = [f for f in detected_faces if f["det_score"] >= 0.5]
    per_face_scores = [
        _query_candidates_similarity(db, f["embedding"], session_student_ids)
        for f in usable_faces
    ]

    matches = match_faces_one_to_one(
        [f["embedding"] for f in usable_faces],
        [],
        per_face_scores,
        settings.FACE_RECOGNITION_THRESHOLD,
        settings.FACE_UNCERTAIN_THRESHOLD,
    )

    recognized = []
    uncertain = []
    faces_overlay = []
    unknown_count = 0

    for face_data, match in zip(usable_faces, matches):
        sid = match["student_id"]
        score = match["score"]
        match_status = match["status"]
        quality_reason = face_data.get("quality", {}).get("reason", "ok")

        if match_status == "recognized" and sid in record_by_student:
            record = record_by_student[sid]
            student = record.student
            if record.status == AttendanceStatus.absent:
                record.status = AttendanceStatus.present
                record.marking_method = MarkingMethod.face_recognition
                record.confidence_score = score
                record.needs_review = False
                record.marked_at = now
                record.marked_by = None
            item = {
                "student_id": sid,
                "usn": student.usn if student else None,
                "name": student.name if student else None,
                "score": score,
                "bbox": face_data["bbox"],
                "status": "recognized",
                "reason": quality_reason,
            }
            recognized.append(item)
            faces_overlay.append(item)
        elif match_status == "uncertain" and sid in record_by_student:
            record = record_by_student[sid]
            student = record.student
            if record.status == AttendanceStatus.absent:
                record.needs_review = True
                record.confidence_score = score
            item = {
                "student_id": sid,
                "usn": student.usn if student else None,
                "name": student.name if student else None,
                "score": score,
                "bbox": face_data["bbox"],
                "status": "uncertain",
                "reason": "The face was blurry or at an angle." if quality_reason != "ok" else "Please confirm this match.",
            }
            uncertain.append(item)
            faces_overlay.append(item)
        else:
            unknown_count += 1
            faces_overlay.append(
                {
                    "student_id": None,
                    "usn": None,
                    "name": "Unknown",
                    "score": score,
                    "bbox": face_data["bbox"],
                    "status": "unknown",
                    "reason": quality_reason,
                }
            )

    db.commit()
    return {
        "recognized": recognized,
        "uncertain": uncertain,
        "faces": faces_overlay,
        "unknown_count": unknown_count,
        "liveness_note": LIVENESS_LIMITATION_NOTE,
    }


@router.patch("/sessions/{session_id}/records/{student_id}", response_model=AttendanceRecordResponse)
def update_record(
    session_id: int,
    student_id: int,
    body: AttendanceRecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    session = _get_session_or_404(session_id, db)
    _verify_session_ownership(session, current_user)
    _verify_modifiable(session)

    record = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.student))
        .filter(AttendanceRecord.session_id == session.id, AttendanceRecord.student_id == student_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found")

    old_status = record.status.value
    new_status = body.status.lower()
    now = get_current_datetime()

    record.status = AttendanceStatus(new_status)
    record.marking_method = MarkingMethod.manual
    record.needs_review = False
    record.marked_at = now
    record.marked_by = current_user.id

    log_audit(
        db,
        current_user.id,
        "manual_attendance_change",
        "AttendanceRecord",
        str(record.id),
        old_value=old_status,
        new_value=new_status,
    )
    db.commit()
    db.refresh(record)
    return _build_record_response(record)


@router.post("/sessions/{session_id}/submit", response_model=AttendanceSessionResponse)
def submit_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    session = _get_session_or_404(session_id, db)
    _verify_session_ownership(session, current_user)
    _verify_modifiable(session)

    now = get_current_datetime()
    session.status = SessionStatus.submitted
    session.submitted_at = now

    log_audit(db, current_user.id, "attendance_submitted", "ClassSession", str(session.id))
    db.flush()
    analytics_service.check_and_notify_shortage(db, session.id)
    db.commit()
    session = _get_session_or_404(session.id, db)
    return _build_session_response(session)


# ══════════════════════════════════════════════════
# POST-DAY HOD-APPROVED CORRECTIONS
# ══════════════════════════════════════════════════

@router.post("/correction-requests", response_model=CorrectionRequestResponse, status_code=status.HTTP_201_CREATED)
def create_correction_request(
    body: CorrectionRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher")),
):
    record = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.session), joinedload(AttendanceRecord.student))
        .filter(AttendanceRecord.id == body.attendance_record_id)
        .first()
    )
    if not record or not record.session:
        raise HTTPException(status_code=404, detail="Attendance record not found")
    if record.session.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not own this session")

    req = AttendanceCorrectionRequest(
        attendance_record_id=record.id,
        requested_by=current_user.id,
        requested_status=body.requested_status,
        reason=body.reason,
        status=CorrectionStatus.pending,
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        current_user.id,
        "request_attendance_correction",
        "AttendanceCorrectionRequest",
        str(req.id),
        old_value=record.status.value,
        new_value=body.requested_status,
        reason=body.reason,
    )
    db.commit()
    db.refresh(req)

    return CorrectionRequestResponse(
        id=req.id,
        attendance_record_id=req.attendance_record_id,
        session_id=record.session_id,
        session_date=record.session.date,
        student_name=record.student.name if record.student else None,
        student_usn=record.student.usn if record.student else None,
        current_status=record.status.value,
        requested_status=req.requested_status,
        reason=req.reason,
        status=req.status.value,
        created_at=req.created_at,
    )


@router.get("/correction-requests", response_model=List[CorrectionRequestResponse])
def list_correction_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod", "teacher")),
):
    rows = (
        db.query(AttendanceCorrectionRequest)
        .options(
            joinedload(AttendanceCorrectionRequest.attendance_record).joinedload(AttendanceRecord.session),
            joinedload(AttendanceCorrectionRequest.attendance_record).joinedload(AttendanceRecord.student),
        )
        .order_by(AttendanceCorrectionRequest.created_at.desc())
        .all()
    )
    items = []
    for req in rows:
        rec = req.attendance_record
        sess = rec.session if rec else None
        if not sess:
            continue
        if current_user.role.value == "teacher" and sess.teacher_id != current_user.id:
            continue
        if current_user.role.value == "hod" and sess.department_id != current_user.department_id:
            continue
        items.append(
            CorrectionRequestResponse(
                id=req.id,
                attendance_record_id=req.attendance_record_id,
                session_id=sess.id,
                session_date=sess.date,
                student_name=rec.student.name if rec.student else None,
                student_usn=rec.student.usn if rec.student else None,
                current_status=rec.status.value,
                requested_status=req.requested_status,
                reason=req.reason,
                status=req.status.value,
                review_comment=req.review_comment,
                created_at=req.created_at,
                reviewed_at=req.reviewed_at,
            )
        )
    return items


@router.post("/correction-requests/{request_id}/approve")
def approve_correction_request(
    request_id: int,
    body: CorrectionDecision = CorrectionDecision(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod")),
):
    req = (
        db.query(AttendanceCorrectionRequest)
        .options(joinedload(AttendanceCorrectionRequest.attendance_record).joinedload(AttendanceRecord.session))
        .filter(AttendanceCorrectionRequest.id == request_id)
        .first()
    )
    if not req or not req.attendance_record or not req.attendance_record.session:
        raise HTTPException(status_code=404, detail="Correction request not found")
    if req.attendance_record.session.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Access denied to this department")
    if req.status != CorrectionStatus.pending:
        raise HTTPException(status_code=400, detail="Request already decided")

    rec = req.attendance_record
    old_status = rec.status.value
    rec.status = AttendanceStatus(req.requested_status)
    rec.marking_method = MarkingMethod.manual
    rec.marked_by = current_user.id
    rec.marked_at = datetime.now(timezone.utc)

    req.status = CorrectionStatus.approved
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.review_comment = body.comment

    log_audit(
        db,
        current_user.id,
        "approve_attendance_correction",
        "AttendanceRecord",
        str(rec.id),
        old_value=old_status,
        new_value=req.requested_status,
        reason=f"{req.reason} | HOD: {body.comment or 'approved'}",
    )
    db.commit()
    return {"message": "Correction approved and applied."}


@router.post("/correction-requests/{request_id}/reject")
def reject_correction_request(
    request_id: int,
    body: CorrectionDecision = CorrectionDecision(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod")),
):
    req = (
        db.query(AttendanceCorrectionRequest)
        .options(joinedload(AttendanceCorrectionRequest.attendance_record).joinedload(AttendanceRecord.session))
        .filter(AttendanceCorrectionRequest.id == request_id)
        .first()
    )
    if not req or not req.attendance_record or not req.attendance_record.session:
        raise HTTPException(status_code=404, detail="Correction request not found")
    if req.attendance_record.session.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Access denied to this department")
    if req.status != CorrectionStatus.pending:
        raise HTTPException(status_code=400, detail="Request already decided")

    req.status = CorrectionStatus.rejected
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.review_comment = body.comment

    log_audit(
        db,
        current_user.id,
        "reject_attendance_correction",
        "AttendanceCorrectionRequest",
        str(req.id),
        reason=body.comment,
    )
    db.commit()
    return {"message": "Correction rejected."}


# ══════════════════════════════════════════════════
# STUDENT ENDPOINTS
# ══════════════════════════════════════════════════

student_router = APIRouter(prefix="/student", tags=["student-attendance"])


@student_router.get("/attendance", response_model=List[StudentAttendanceRecord])
def get_student_attendance(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("student")),
):
    student = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    records = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.session).joinedload(ClassSession.subject))
        .join(ClassSession, ClassSession.id == AttendanceRecord.session_id)
        .filter(
            AttendanceRecord.student_id == student.id,
            ClassSession.status == SessionStatus.submitted,
        )
        .order_by(ClassSession.date.desc(), ClassSession.period_number.desc())
        .all()
    )

    return [
        StudentAttendanceRecord(
            id=r.id,
            date=r.session.date,
            status=r.status.value,
            marking_method=r.marking_method.value,
            session_id=r.session_id,
            subject_id=r.subject_id or r.session.subject_id,
            subject_name=r.session.subject.name if r.session.subject else None,
            period_number=r.session.period_number or 1,
        )
        for r in records
    ]
