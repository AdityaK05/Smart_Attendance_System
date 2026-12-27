"""
Phase 5 Academic & Operations API:
- Subjects CRUD
- Timetable CRUD
- Holiday calendar CRUD
- Attendance Disputes (raise / list / resolve)
- Notifications (list / mark read / mark all read)
"""
from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_active_user, require_role
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.dispute import AttendanceDispute, DisputeStatus
from app.models.holiday import Holiday
from app.models.notification import Notification
from app.models.session import ClassSession
from app.models.student import StudentProfile
from app.models.subject import Subject
from app.models.teacher import TeacherProfile
from app.models.timetable import Timetable
from app.models.user import User
from app.services.audit import log_audit

router = APIRouter(tags=["academics"])


# ── Schemas ──

class SubjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=50)
    semester: int = Field(..., ge=1, le=10)


class TimetableCreate(BaseModel):
    subject_id: int = Field(..., ge=1)
    teacher_user_id: int = Field(..., ge=1)
    semester: int = Field(..., ge=1, le=10)
    section: str = Field(..., min_length=1, max_length=10)
    day_of_week: str = Field(..., pattern=r"^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)$")
    start_time: time
    end_time: time


class HolidayCreate(BaseModel):
    date: date
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = Field(None, max_length=500)
    department_id: Optional[int] = Field(None, ge=1)


class DisputeCreate(BaseModel):
    attendance_record_id: int = Field(..., ge=1)
    reason: str = Field(..., min_length=5, max_length=500)


class DisputeResolve(BaseModel):
    status: str = Field(..., pattern=r"^(approved|rejected)$")
    comment: Optional[str] = Field(None, max_length=500)


# ── Subjects ──

@router.post("/subjects", status_code=status.HTTP_201_CREATED)
def create_subject(
    body: SubjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod", "primary_admin")),
):
    if current_user.department_id is None:
        raise HTTPException(status_code=400, detail="Only department-scoped users can create subjects here.")
    existing = db.query(Subject).filter(Subject.code == body.code.strip().upper()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Subject code already exists.")

    subj = Subject(
        name=body.name.strip(),
        code=body.code.strip().upper(),
        semester=body.semester,
        department_id=current_user.department_id,
        is_active=True,
    )
    db.add(subj)
    db.flush()
    log_audit(db, current_user.id, "create_subject", "Subject", str(subj.id), new_value={"code": subj.code})
    db.commit()
    db.refresh(subj)
    return {
        "id": subj.id,
        "name": subj.name,
        "code": subj.code,
        "semester": subj.semester,
        "department_id": subj.department_id,
        "is_active": subj.is_active,
    }


@router.get("/subjects")
def list_subjects(
    semester: Optional[int] = Query(None, ge=1, le=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = db.query(Subject).filter(Subject.is_active == True)
    if current_user.role.value != "primary_admin" and current_user.department_id is not None:
        q = q.filter(Subject.department_id == current_user.department_id)
    if semester:
        q = q.filter(Subject.semester == semester)
    rows = q.order_by(Subject.semester, Subject.name).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "code": s.code,
            "semester": s.semester,
            "department_id": s.department_id,
            "is_active": s.is_active,
        }
        for s in rows
    ]


@router.delete("/subjects/{subject_id}")
def deactivate_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod")),
):
    subj = db.query(Subject).filter(
        Subject.id == subject_id, Subject.department_id == current_user.department_id
    ).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found.")
    subj.is_active = False
    log_audit(db, current_user.id, "deactivate_subject", "Subject", str(subj.id))
    db.commit()
    return {"message": "Subject removed."}


# ── Timetable ──

@router.post("/timetable", status_code=status.HTTP_201_CREATED)
def create_timetable_entry(
    body: TimetableCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod")),
):
    if body.end_time <= body.start_time:
        raise HTTPException(status_code=422, detail="end_time must be after start_time.")

    subj = db.query(Subject).filter(
        Subject.id == body.subject_id, Subject.department_id == current_user.department_id
    ).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found in your department.")

    teacher_profile = (
        db.query(TeacherProfile)
        .join(User, User.id == TeacherProfile.user_id)
        .filter(TeacherProfile.user_id == body.teacher_user_id, User.department_id == current_user.department_id)
        .first()
    )
    if not teacher_profile:
        raise HTTPException(status_code=404, detail="Teacher not found in your department.")

    entry = Timetable(
        subject_id=subj.id,
        teacher_id=teacher_profile.id,
        semester=body.semester,
        section=body.section.strip().upper(),
        day_of_week=body.day_of_week,
        start_time=body.start_time,
        end_time=body.end_time,
        is_active=True,
    )
    db.add(entry)
    db.flush()
    log_audit(db, current_user.id, "create_timetable", "Timetable", str(entry.id))
    db.commit()
    db.refresh(entry)
    return {
        "id": entry.id,
        "subject_id": entry.subject_id,
        "subject_name": subj.name,
        "teacher_name": teacher_profile.name,
        "semester": entry.semester,
        "section": entry.section,
        "day_of_week": entry.day_of_week,
        "start_time": entry.start_time.strftime("%H:%M"),
        "end_time": entry.end_time.strftime("%H:%M"),
    }


@router.get("/timetable")
def list_timetable(
    semester: Optional[int] = Query(None, ge=1, le=10),
    section: Optional[str] = Query(None, max_length=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = (
        db.query(Timetable)
        .options(joinedload(Timetable.subject), joinedload(Timetable.teacher))
        .filter(Timetable.is_active == True)
    )
    if current_user.role.value != "primary_admin" and current_user.department_id is not None:
        q = q.join(Subject, Subject.id == Timetable.subject_id).filter(
            Subject.department_id == current_user.department_id
        )
    if semester:
        q = q.filter(Timetable.semester == semester)
    if section:
        q = q.filter(Timetable.section == section.strip().upper())

    entries = q.order_by(Timetable.day_of_week, Timetable.start_time).all()
    return [
        {
            "id": e.id,
            "subject_id": e.subject_id,
            "subject_name": e.subject.name if e.subject else None,
            "subject_code": e.subject.code if e.subject else None,
            "teacher_id": e.teacher_id,
            "teacher_name": e.teacher.name if e.teacher else None,
            "semester": e.semester,
            "section": e.section,
            "day_of_week": e.day_of_week,
            "start_time": e.start_time.strftime("%H:%M"),
            "end_time": e.end_time.strftime("%H:%M"),
        }
        for e in entries
    ]


@router.delete("/timetable/{entry_id}")
def delete_timetable_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("hod")),
):
    entry = (
        db.query(Timetable)
        .options(joinedload(Timetable.subject))
        .filter(Timetable.id == entry_id)
        .first()
    )
    if not entry or (entry.subject and entry.subject.department_id != current_user.department_id):
        raise HTTPException(status_code=404, detail="Timetable entry not found.")
    entry.is_active = False
    db.commit()
    return {"message": "Timetable entry removed."}


# ── Holidays ──

@router.post("/holidays", status_code=status.HTTP_201_CREATED)
def create_holiday(
    body: HolidayCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("primary_admin", "hod")),
):
    dept_id = body.department_id if current_user.role.value == "primary_admin" else current_user.department_id
    existing = db.query(Holiday).filter(Holiday.date == body.date, Holiday.department_id == dept_id).first()
    if existing:
        raise HTTPException(status_code=409, detail="Holiday already exists for this date.")
    h = Holiday(
        date=body.date,
        name=body.name.strip(),
        description=body.description,
        department_id=dept_id,
        created_by=current_user.id,
    )
    db.add(h)
    db.flush()
    log_audit(db, current_user.id, "create_holiday", "Holiday", str(h.id), new_value={"date": str(h.date), "name": h.name})
    db.commit()
    db.refresh(h)
    return {
        "id": h.id,
        "date": h.date,
        "name": h.name,
        "description": h.description,
        "department_id": h.department_id,
    }


@router.get("/holidays")
def list_holidays(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = db.query(Holiday)
    if current_user.role.value != "primary_admin" and current_user.department_id is not None:
        q = q.filter((Holiday.department_id.is_(None)) | (Holiday.department_id == current_user.department_id))
    rows = q.order_by(Holiday.date.asc()).all()
    return [
        {
            "id": h.id,
            "date": h.date,
            "name": h.name,
            "description": h.description,
            "department_id": h.department_id,
        }
        for h in rows
    ]


@router.delete("/holidays/{holiday_id}")
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("primary_admin", "hod")),
):
    h = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found.")
    if current_user.role.value == "hod" and h.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Cannot delete holiday from another department.")
    db.delete(h)
    db.commit()
    return {"message": "Holiday removed."}


# ── Attendance Disputes ──

@router.post("/disputes", status_code=status.HTTP_201_CREATED)
def create_dispute(
    body: DisputeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("student")),
):
    student = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")

    record = (
        db.query(AttendanceRecord)
        .options(joinedload(AttendanceRecord.session))
        .filter(
            AttendanceRecord.id == body.attendance_record_id,
            AttendanceRecord.student_id == student.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Attendance record not found.")

    existing = db.query(AttendanceDispute).filter(
        AttendanceDispute.attendance_record_id == record.id,
        AttendanceDispute.status == DisputeStatus.pending,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="A dispute is already open for this class.")

    dispute = AttendanceDispute(
        attendance_record_id=record.id,
        student_id=student.id,
        reason=body.reason.strip(),
        status=DisputeStatus.pending,
    )
    db.add(dispute)
    db.flush()

    if record.session and record.session.teacher_id:
        db.add(
            Notification(
                recipient_user_id=record.session.teacher_id,
                notification_type="dispute_raised",
                title="New attendance dispute",
                message=f"{student.name} ({student.usn}) raised a dispute for {record.session.date}.",
            )
        )

    log_audit(db, current_user.id, "raise_dispute", "AttendanceDispute", str(dispute.id))
    db.commit()
    db.refresh(dispute)
    return {
        "id": dispute.id,
        "attendance_record_id": dispute.attendance_record_id,
        "reason": dispute.reason,
        "status": dispute.status.value,
        "created_at": dispute.created_at,
    }


@router.get("/disputes")
def list_disputes(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("student", "teacher", "hod")),
):
    q = (
        db.query(AttendanceDispute)
        .options(
            joinedload(AttendanceDispute.student),
            joinedload(AttendanceDispute.attendance_record).joinedload(AttendanceRecord.session).joinedload(ClassSession.subject),
        )
        .order_by(AttendanceDispute.created_at.desc())
    )
    rows = q.all()
    items = []
    for d in rows:
        rec = d.attendance_record
        sess = rec.session if rec else None
        if not sess:
            continue
        if current_user.role.value == "student":
            if not d.student or d.student.user_id != current_user.id:
                continue
        elif current_user.role.value == "teacher":
            if sess.teacher_id != current_user.id:
                continue
        elif current_user.role.value == "hod":
            if sess.department_id != current_user.department_id:
                continue
        items.append(
            {
                "id": d.id,
                "attendance_record_id": d.attendance_record_id,
                "session_date": sess.date,
                "subject_name": sess.subject.name if sess.subject else "General Class",
                "student_name": d.student.name if d.student else None,
                "student_usn": d.student.usn if d.student else None,
                "reason": d.reason,
                "status": d.status.value,
                "resolution_comment": d.resolution_comment,
                "created_at": d.created_at,
                "resolved_at": d.resolved_at,
            }
        )
    return items


@router.post("/disputes/{dispute_id}/resolve")
def resolve_dispute(
    dispute_id: int,
    body: DisputeResolve,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("teacher", "hod")),
):
    dispute = (
        db.query(AttendanceDispute)
        .options(
            joinedload(AttendanceDispute.student),
            joinedload(AttendanceDispute.attendance_record).joinedload(AttendanceRecord.session),
        )
        .filter(AttendanceDispute.id == dispute_id)
        .first()
    )
    if not dispute or not dispute.attendance_record or not dispute.attendance_record.session:
        raise HTTPException(status_code=404, detail="Dispute not found.")

    sess = dispute.attendance_record.session
    if current_user.role.value == "teacher" and sess.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if current_user.role.value == "hod" and sess.department_id != current_user.department_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if dispute.status != DisputeStatus.pending:
        raise HTTPException(status_code=400, detail="Dispute already resolved.")

    dispute.status = DisputeStatus(body.status)
    dispute.resolved_by = current_user.id
    dispute.resolved_at = datetime.now(timezone.utc)
    dispute.resolution_comment = body.comment

    if body.status == "approved":
        dispute.attendance_record.status = AttendanceStatus.present
        dispute.attendance_record.marking_method = "manual"
        dispute.attendance_record.marked_by = current_user.id
        dispute.attendance_record.marked_at = datetime.now(timezone.utc)

    if dispute.student:
        db.add(
            Notification(
                recipient_user_id=dispute.student.user_id,
                notification_type="dispute_resolved",
                title=f"Dispute {body.status}",
                message=f"Your dispute for {sess.date} was {body.status}. {body.comment or ''}".strip(),
            )
        )

    log_audit(
        db,
        current_user.id,
        "resolve_dispute",
        "AttendanceDispute",
        str(dispute.id),
        new_value={"status": body.status},
        reason=body.comment,
    )
    db.commit()
    return {"message": f"Dispute {body.status}."}


# ── Notifications ──

@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = db.query(Notification).filter(Notification.recipient_user_id == current_user.id)
    if unread_only:
        q = q.filter(Notification.is_read == False)
    rows = q.order_by(Notification.created_at.desc()).limit(100).all()
    return [
        {
            "id": n.id,
            "notification_type": n.notification_type,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    n = db.query(Notification).filter(
        Notification.id == notification_id, Notification.recipient_user_id == current_user.id
    ).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Marked as read."}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    db.query(Notification).filter(
        Notification.recipient_user_id == current_user.id, Notification.is_read == False
    ).update({"is_read": True, "read_at": datetime.now(timezone.utc)})
    db.commit()
    return {"message": "All notifications marked as read."}
