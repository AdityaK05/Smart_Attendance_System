"""
Face registration, versioned consent, privacy opt-out/deletion, duplicate check,
teacher/HOD-approved re-enrolment, and off-event-loop recognition endpoints.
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
from app.models.face import FaceEmbedding
from app.models.face_request import FaceReRegistrationRequest, ReRegistrationStatus
from app.models.student import StudentProfile
from app.models.user import User
from app.schemas.face import (
    ConsentRequest,
    FaceRegistrationResponse,
    FaceStatusResponse,
    RecognitionTestResponse,
    RecognizedFace,
    ReRegistrationDecision,
    ReRegistrationRequestCreate,
    ReRegistrationRequestResponse,
)
from app.services.audit import log_audit
from app.services.face_service import (
    LIVENESS_LIMITATION_NOTE,
    FaceRecognitionError,
    face_service,
    match_faces_one_to_one,
    validate_uploaded_image,
)

face_register_limiter = RateLimiter(max_requests=5, window_seconds=60, namespace="face_reg")
face_recognition_limiter = RateLimiter(max_requests=20, window_seconds=60, namespace="face_rec")

router = APIRouter(prefix="/face", tags=["Face Recognition"])
logger = logging.getLogger(__name__)


def _check_duplicate_face(db: Session, embedding: List[float], own_student_id: int) -> None:
    """Rejects enrolment if the embedding closely matches another active student."""
    other_faces = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.is_active == True, FaceEmbedding.student_id != own_student_id)
        .all()
    )
    for other in other_faces:
        other_emb = other.embedding.tolist() if hasattr(other.embedding, "tolist") else other.embedding
        score = face_service.compute_similarity(embedding, other_emb)
        if score >= settings.FACE_DUPLICATE_THRESHOLD:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This face matches an existing registered student. Please contact your HOD if this is an error.",
            )


@router.get("/student/status", response_model=FaceStatusResponse)
def get_face_registration_status(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    student_profile = current_user.student_profile
    if not student_profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    active_face = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.student_id == student_profile.id, FaceEmbedding.is_active == True)
        .first()
    )
    pending_req = (
        db.query(FaceReRegistrationRequest)
        .filter(
            FaceReRegistrationRequest.student_id == student_profile.id,
            FaceReRegistrationRequest.status == ReRegistrationStatus.pending,
        )
        .first()
    )
    approved_req = (
        db.query(FaceReRegistrationRequest)
        .filter(
            FaceReRegistrationRequest.student_id == student_profile.id,
            FaceReRegistrationRequest.status == ReRegistrationStatus.approved,
        )
        .order_by(FaceReRegistrationRequest.reviewed_at.desc())
        .first()
    )

    return FaceStatusResponse(
        face_registered=active_face is not None,
        consent_version=student_profile.biometric_consent_version,
        required_consent_version=settings.BIOMETRIC_CONSENT_VERSION,
        consented_at=student_profile.biometric_consented_at,
        face_opted_out=bool(student_profile.face_opted_out),
        pending_reregistration_request=pending_req is not None,
        reregistration_approved=approved_req is not None,
    )


@router.post("/student/consent")
def record_biometric_consent(
    body: ConsentRequest,
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Records versioned consent or opt-out (students who decline receive manual attendance)."""
    profile = current_user.student_profile
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    now = datetime.now(timezone.utc)
    if body.accepted:
        profile.biometric_consent_version = body.consent_version
        profile.biometric_consented_at = now
        profile.face_opted_out = False
        log_audit(
            db, current_user.id, "biometric_consent_given", "StudentProfile", str(profile.id),
            new_value={"version": body.consent_version},
        )
        db.commit()
        return {"message": "Consent recorded.", "consent_version": body.consent_version, "face_opted_out": False}

    # Opt-out: remove active embeddings and mark manual-only
    db.query(FaceEmbedding).filter(FaceEmbedding.student_id == profile.id, FaceEmbedding.is_active == True).update(
        {"is_active": False}
    )
    profile.biometric_consent_version = None
    profile.biometric_consented_at = None
    profile.face_opted_out = True
    log_audit(db, current_user.id, "biometric_opt_out", "StudentProfile", str(profile.id))
    db.commit()
    return {
        "message": "Opted out of face attendance. Your teacher will mark you manually.",
        "face_opted_out": True,
    }


@router.delete("/student/data")
def delete_my_face_data(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Allows a student to permanently delete all stored face embeddings and switch to manual attendance."""
    profile = current_user.student_profile
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    deleted = db.query(FaceEmbedding).filter(FaceEmbedding.student_id == profile.id).delete()
    profile.biometric_consent_version = None
    profile.biometric_consented_at = None
    profile.face_opted_out = True
    log_audit(
        db, current_user.id, "delete_face_data", "StudentProfile", str(profile.id),
        new_value={"embeddings_deleted": deleted},
    )
    db.commit()
    return {"message": "Your face data has been deleted. Attendance will be marked manually."}


@router.post("/student/reregister-request", response_model=ReRegistrationRequestResponse)
def request_reregistration(
    body: ReRegistrationRequestCreate,
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    """Student requests teacher/HOD approval before re-enrolling their face."""
    profile = current_user.student_profile
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    existing = (
        db.query(FaceReRegistrationRequest)
        .filter(
            FaceReRegistrationRequest.student_id == profile.id,
            FaceReRegistrationRequest.status == ReRegistrationStatus.pending,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="You already have a pending re-enrolment request.")

    req = FaceReRegistrationRequest(
        student_id=profile.id,
        reason=body.reason,
        status=ReRegistrationStatus.pending,
    )
    db.add(req)
    db.flush()
    log_audit(db, current_user.id, "request_face_reregister", "FaceReRegistrationRequest", str(req.id))
    db.commit()
    db.refresh(req)

    return ReRegistrationRequestResponse(
        id=req.id,
        student_id=req.student_id,
        student_name=profile.name,
        student_usn=profile.usn,
        reason=req.reason,
        status=req.status.value,
        created_at=req.created_at,
    )


@router.get("/reregister-requests", response_model=List[ReRegistrationRequestResponse])
def list_reregistration_requests(
    current_user: User = Depends(require_role("hod", "teacher")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FaceReRegistrationRequest)
        .options(joinedload(FaceReRegistrationRequest.student).joinedload(StudentProfile.user))
        .filter(FaceReRegistrationRequest.status == ReRegistrationStatus.pending)
        .order_by(FaceReRegistrationRequest.created_at.desc())
        .all()
    )
    result = []
    for req in rows:
        if req.student and req.student.user and req.student.user.department_id == current_user.department_id:
            result.append(
                ReRegistrationRequestResponse(
                    id=req.id,
                    student_id=req.student_id,
                    student_name=req.student.name,
                    student_usn=req.student.usn,
                    reason=req.reason,
                    status=req.status.value,
                    review_comment=req.review_comment,
                    created_at=req.created_at,
                    reviewed_at=req.reviewed_at,
                )
            )
    return result


@router.post("/reregister-requests/{request_id}/approve")
def approve_reregistration_request(
    request_id: int,
    body: ReRegistrationDecision = ReRegistrationDecision(),
    current_user: User = Depends(require_role("hod", "teacher")),
    db: Session = Depends(get_db),
):
    req = (
        db.query(FaceReRegistrationRequest)
        .options(joinedload(FaceReRegistrationRequest.student).joinedload(StudentProfile.user))
        .filter(FaceReRegistrationRequest.id == request_id)
        .first()
    )
    if not req or not req.student or not req.student.user:
        raise HTTPException(status_code=404, detail="Request not found")
    if req.student.user.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Access denied to this department")

    req.status = ReRegistrationStatus.approved
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.review_comment = body.comment
    log_audit(db, current_user.id, "approve_face_reregister", "FaceReRegistrationRequest", str(req.id))
    db.commit()
    return {"message": "Re-enrolment approved."}


@router.post("/reregister-requests/{request_id}/reject")
def reject_reregistration_request(
    request_id: int,
    body: ReRegistrationDecision = ReRegistrationDecision(),
    current_user: User = Depends(require_role("hod", "teacher")),
    db: Session = Depends(get_db),
):
    req = (
        db.query(FaceReRegistrationRequest)
        .options(joinedload(FaceReRegistrationRequest.student).joinedload(StudentProfile.user))
        .filter(FaceReRegistrationRequest.id == request_id)
        .first()
    )
    if not req or not req.student or not req.student.user:
        raise HTTPException(status_code=404, detail="Request not found")
    if req.student.user.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Access denied to this department")

    req.status = ReRegistrationStatus.rejected
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.review_comment = body.comment
    log_audit(db, current_user.id, "reject_face_reregister", "FaceReRegistrationRequest", str(req.id))
    db.commit()
    return {"message": "Re-enrolment rejected."}


async def _process_and_save_registration(
    frames: List[UploadFile],
    student_profile: StudentProfile,
    current_user: User,
    db: Session,
    is_reregister: bool = False,
) -> FaceRegistrationResponse:
    if len(frames) < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No frames provided.")

    # Always validate uploaded files first (MIME, size, decode, dimensions)
    frame_bytes_list: List[bytes] = []
    for f in frames:
        f_bytes = await validate_uploaded_image(f)
        frame_bytes_list.append(f_bytes)

    if not student_profile.biometric_consent_version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please review and accept the biometric privacy consent before enrolling your face.",
        )

    if len(frame_bytes_list) < settings.FACE_MIN_REG_FRAMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please provide at least {settings.FACE_MIN_REG_FRAMES} clear photos.",
        )

    try:
        embedding, good_count = await face_service.process_registration_frames_async(frame_bytes_list)
    except FaceRecognitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected face processing error: {type(exc).__name__}")
        raise HTTPException(status_code=500, detail="Could not process face photos. Please try again.")

    _check_duplicate_face(db, embedding, student_profile.id)

    try:
        if is_reregister:
            db.query(FaceEmbedding).filter(
                FaceEmbedding.student_id == student_profile.id,
                FaceEmbedding.is_active == True,
            ).update({"is_active": False})
            # Consume approved request
            approved = (
                db.query(FaceReRegistrationRequest)
                .filter(
                    FaceReRegistrationRequest.student_id == student_profile.id,
                    FaceReRegistrationRequest.status == ReRegistrationStatus.approved,
                )
                .first()
            )
            if approved:
                approved.review_comment = (approved.review_comment or "") + " [used]"
                approved.status = ReRegistrationStatus.rejected

        db.add(
            FaceEmbedding(
                student_id=student_profile.id,
                embedding=embedding,
                model_name="insightface_buffalo_l",
                is_active=True,
            )
        )
        log_audit(
            db,
            current_user.id,
            "face_reregistered" if is_reregister else "face_registered",
            "StudentProfile",
            str(student_profile.id),
            new_value={"good_frames": good_count},
        )
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.error(f"Database error during face registration: {type(exc).__name__}")
        raise HTTPException(status_code=500, detail="Failed to save face registration.")

    return FaceRegistrationResponse(
        success=True,
        face_registered=True,
        message="Face registered successfully.",
        good_frames_used=good_count,
        liveness_note=LIVENESS_LIMITATION_NOTE,
    )


@router.post("/student/register", response_model=FaceRegistrationResponse)
async def register_face(
    request: Request,
    frames: List[UploadFile] = File(...),
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    face_register_limiter(request, account_id=str(current_user.id))
    student_profile = current_user.student_profile
    if not student_profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    existing_face = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.student_id == student_profile.id, FaceEmbedding.is_active == True)
        .first()
    )
    if existing_face:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Face is already registered. Request teacher or HOD approval to re-enrol.",
        )

    return await _process_and_save_registration(frames, student_profile, current_user, db)


@router.post("/student/reregister", response_model=FaceRegistrationResponse)
async def reregister_face(
    request: Request,
    frames: List[UploadFile] = File(...),
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
):
    face_register_limiter(request, account_id=str(current_user.id))
    student_profile = current_user.student_profile
    if not student_profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    if not settings.ALLOW_SELF_ENROLL_REREGISTER:
        approved = (
            db.query(FaceReRegistrationRequest)
            .filter(
                FaceReRegistrationRequest.student_id == student_profile.id,
                FaceReRegistrationRequest.status == ReRegistrationStatus.approved,
            )
            .first()
        )
        if not approved:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Re-enrolment requires teacher or HOD approval. Please submit a request first.",
            )

    return await _process_and_save_registration(frames, student_profile, current_user, db, is_reregister=True)


@router.post("/test-recognition", response_model=RecognitionTestResponse)
async def test_recognition(
    request: Request,
    image: UploadFile = File(...),
    current_user: User = Depends(require_role("primary_admin", "hod", "teacher")),
    db: Session = Depends(get_db),
):
    face_recognition_limiter(request, account_id=str(current_user.id))
    image_bytes = await validate_uploaded_image(image)

    try:
        detected_faces = await face_service.detect_and_embed_faces_async(image_bytes)
    except FaceRecognitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    active_embeddings = (
        db.query(FaceEmbedding)
        .options(joinedload(FaceEmbedding.student).joinedload(StudentProfile.user))
        .filter(FaceEmbedding.is_active == True)
        .all()
    )
    active_embeddings = [
        e for e in active_embeddings
        if e.student and e.student.user and e.student.user.is_active and e.student.status.value == "active"
    ]
    student_dict = {e.student_id: e.student for e in active_embeddings}

    per_face_scores = []
    for d_face in detected_faces:
        score_map = {}
        for db_face in active_embeddings:
            emb = db_face.embedding.tolist() if hasattr(db_face.embedding, "tolist") else db_face.embedding
            score_map[db_face.student_id] = face_service.compute_similarity(d_face["embedding"], emb)
        per_face_scores.append(score_map)

    assignments = match_faces_one_to_one(
        [d["embedding"] for d in detected_faces],
        [],
        per_face_scores,
        settings.FACE_RECOGNITION_THRESHOLD,
        settings.FACE_UNCERTAIN_THRESHOLD,
    )

    results = []
    for d_face, match in zip(detected_faces, assignments):
        sid = match["student_id"]
        student = student_dict.get(sid) if sid is not None else None
        results.append(
            RecognizedFace(
                bbox=d_face["bbox"],
                student_id=student.id if student else None,
                usn=student.usn if student else None,
                name=student.name if student else None,
                match_score=match["score"],
                recognized=match["status"] == "recognized",
                needs_review=match["status"] == "uncertain",
                reason=match["status"],
            )
        )

    return RecognitionTestResponse(faces=results)
