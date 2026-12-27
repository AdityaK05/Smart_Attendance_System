import csv
import io
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.api.auth import revoke_all_user_sessions
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_role
from app.core.security import generate_temporary_password, get_password_hash, validate_password_policy
from app.models.attendance import AttendanceRecord
from app.models.department import Department
from app.models.student import StudentProfile, StudentStatus
from app.models.subject import Subject
from app.models.teacher import TeacherProfile
from app.models.teacher_assignment import TeacherAssignment
from app.models.transfer import StudentTransfer, TransferStatus
from app.models.user import User, UserRole
from app.schemas.department import DepartmentResponse
from app.schemas.student import (
    StudentCreate,
    StudentCreationResponse,
    StudentProfileResponse,
    StudentResponse,
    StudentTransferRequest,
    StudentTransferResponse,
    StudentUpdate,
    TransferDecisionRequest,
)
from app.schemas.teacher import (
    TeacherAssignmentCreate,
    TeacherAssignmentResponse,
    TeacherCreate,
    TeacherCreationResponse,
    TeacherProfileResponse,
    TeacherResponse,
    TeacherUpdate,
)
from app.services.audit import log_audit

router = APIRouter(prefix="/hod", tags=["hod"])


@router.get("/departments", response_model=List[DepartmentResponse])
def list_departments_for_hod(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    """Allows HODs to list departments (e.g., to pick a target for student transfer requests)."""
    return db.query(Department).order_by(Department.name).all()


# ── Teachers ──

@router.post("/teachers", response_model=TeacherCreationResponse)
def create_teacher(
    request: TeacherCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    existing_employee = db.query(TeacherProfile).filter(TeacherProfile.employee_id == request.employee_id).first()
    if existing_employee:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee ID already exists")

    existing_user = db.query(User).filter(User.email == request.employee_id).first()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User login ID already exists")

    temp_password = generate_temporary_password()
    teacher_user = User(
        email=request.employee_id,
        full_name=request.name,
        password_hash=get_password_hash(temp_password),
        role=UserRole.teacher,
        department_id=current_user.department_id,
        is_active=True,
        must_change_password=True,
    )
    db.add(teacher_user)
    db.flush()

    teacher_profile = TeacherProfile(
        user_id=teacher_user.id,
        employee_id=request.employee_id,
        name=request.name,
    )
    db.add(teacher_profile)
    log_audit(
        db,
        current_user.id,
        "create_teacher",
        "User",
        str(teacher_user.id),
        new_value={"employee_id": request.employee_id, "department_id": current_user.department_id},
    )
    db.commit()
    db.refresh(teacher_user)
    db.refresh(teacher_profile)

    return TeacherCreationResponse(
        teacher=TeacherResponse(
            id=teacher_user.id,
            is_active=teacher_user.is_active,
            department_id=teacher_user.department_id,
            profile=TeacherProfileResponse.model_validate(teacher_profile),
            created_at=teacher_user.created_at,
        ),
        temporary_password=temp_password,
    )


@router.get("/teachers", response_model=List[TeacherResponse])
def list_teachers(
    search: Optional[str] = Query(None, max_length=100),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    q = (
        db.query(User)
        .options(joinedload(User.teacher_profile))
        .outerjoin(TeacherProfile)
        .filter(User.role == UserRole.teacher, User.department_id == current_user.department_id)
    )
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter((TeacherProfile.name.ilike(pattern)) | (TeacherProfile.employee_id.ilike(pattern)))
    teachers = q.order_by(User.id).offset(offset).limit(limit).all()
    return [
        TeacherResponse(
            id=t.id,
            is_active=t.is_active,
            department_id=t.department_id,
            profile=TeacherProfileResponse.model_validate(t.teacher_profile) if t.teacher_profile else None,
            created_at=t.created_at,
        )
        for t in teachers
    ]


@router.get("/teachers/{teacher_id}", response_model=TeacherResponse)
def get_teacher(
    teacher_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    teacher = (
        db.query(User)
        .options(joinedload(User.teacher_profile))
        .filter(User.id == teacher_id, User.role == UserRole.teacher)
        .first()
    )
    if not teacher or teacher.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")

    return TeacherResponse(
        id=teacher.id,
        is_active=teacher.is_active,
        department_id=teacher.department_id,
        profile=TeacherProfileResponse.model_validate(teacher.teacher_profile) if teacher.teacher_profile else None,
        created_at=teacher.created_at,
    )


@router.patch("/teachers/{teacher_id}", response_model=TeacherResponse)
def update_teacher(
    teacher_id: int,
    request: TeacherUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    teacher = (
        db.query(User)
        .options(joinedload(User.teacher_profile))
        .filter(User.id == teacher_id, User.role == UserRole.teacher)
        .first()
    )
    if not teacher or teacher.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")

    old_data = {"is_active": teacher.is_active}
    new_data = {}

    if request.is_active is not None:
        teacher.is_active = request.is_active
        new_data["is_active"] = request.is_active
        if not request.is_active:
            revoke_all_user_sessions(db, teacher)

    if teacher.teacher_profile:
        old_data["name"] = teacher.teacher_profile.name
        old_data["employee_id"] = teacher.teacher_profile.employee_id
        if request.name is not None:
            teacher.teacher_profile.name = request.name
            teacher.full_name = request.name
            new_data["name"] = request.name
        if request.employee_id is not None and request.employee_id != teacher.teacher_profile.employee_id:
            existing = db.query(TeacherProfile).filter(TeacherProfile.employee_id == request.employee_id).first()
            if existing:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee ID already exists")
            teacher.teacher_profile.employee_id = request.employee_id
            teacher.email = request.employee_id
            new_data["employee_id"] = request.employee_id

    log_audit(db, current_user.id, "update_teacher", "User", str(teacher.id), old_value=old_data, new_value=new_data)
    db.commit()
    db.refresh(teacher)

    return TeacherResponse(
        id=teacher.id,
        is_active=teacher.is_active,
        department_id=teacher.department_id,
        profile=TeacherProfileResponse.model_validate(teacher.teacher_profile) if teacher.teacher_profile else None,
        created_at=teacher.created_at,
    )


@router.post("/teachers/{teacher_id}/deactivate")
def deactivate_teacher(
    teacher_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    teacher = db.query(User).filter(User.id == teacher_id, User.role == UserRole.teacher).first()
    if not teacher or teacher.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")

    old_data = {"is_active": teacher.is_active}
    teacher.is_active = False
    revoke_all_user_sessions(db, teacher)

    log_audit(
        db, current_user.id, "deactivate_teacher", "User", str(teacher.id), old_value=old_data, new_value={"is_active": False}
    )
    db.commit()
    return {"message": "Teacher deactivated successfully"}


@router.post("/teachers/{teacher_id}/activate")
def activate_teacher(
    teacher_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    teacher = db.query(User).filter(User.id == teacher_id, User.role == UserRole.teacher).first()
    if not teacher or teacher.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")

    teacher.is_active = True
    log_audit(db, current_user.id, "activate_teacher", "User", str(teacher.id), new_value={"is_active": True})
    db.commit()
    return {"message": "Teacher activated successfully"}


@router.post("/teachers/{teacher_id}/reset-password")
def reset_teacher_password(
    teacher_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    teacher = db.query(User).filter(User.id == teacher_id, User.role == UserRole.teacher).first()
    if not teacher or teacher.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found")

    temp_password = generate_temporary_password()
    teacher.password_hash = get_password_hash(temp_password)
    teacher.must_change_password = True
    revoke_all_user_sessions(db, teacher)

    log_audit(
        db, current_user.id, "reset_teacher_password", "User", str(teacher.id), new_value={"must_change_password": True}
    )
    db.commit()
    return {"message": "Password reset successfully", "temporary_password": temp_password}


# ── Teacher Assignments ──

@router.post("/assignments", response_model=TeacherAssignmentResponse, status_code=status.HTTP_201_CREATED)
def create_assignment(
    body: TeacherAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    teacher = db.query(User).filter(
        User.id == body.teacher_id,
        User.role == UserRole.teacher,
        User.department_id == current_user.department_id,
    ).first()
    if not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher not found in your department")

    subject = None
    if body.subject_id is not None:
        subject = db.query(Subject).filter(
            Subject.id == body.subject_id, Subject.department_id == current_user.department_id
        ).first()
        if not subject:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found in your department")

    existing = db.query(TeacherAssignment).filter(
        TeacherAssignment.teacher_id == body.teacher_id,
        TeacherAssignment.subject_id == body.subject_id,
        TeacherAssignment.semester == body.semester,
        TeacherAssignment.section == body.section,
    ).first()
    if existing:
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        assignment = existing
    else:
        assignment = TeacherAssignment(
            teacher_id=body.teacher_id,
            department_id=current_user.department_id,
            subject_id=body.subject_id,
            semester=body.semester,
            section=body.section,
            is_active=True,
        )
        db.add(assignment)
        db.flush()
        log_audit(
            db,
            current_user.id,
            "assign_teacher_class",
            "TeacherAssignment",
            str(assignment.id),
            new_value={
                "teacher_id": body.teacher_id,
                "subject_id": body.subject_id,
                "semester": body.semester,
                "section": body.section,
            },
        )
        db.commit()
        db.refresh(assignment)

    return TeacherAssignmentResponse(
        id=assignment.id,
        teacher_id=assignment.teacher_id,
        teacher_name=teacher.teacher_profile.name if teacher.teacher_profile else teacher.email,
        department_id=assignment.department_id,
        subject_id=assignment.subject_id,
        subject_name=subject.name if subject else None,
        subject_code=subject.code if subject else None,
        semester=assignment.semester,
        section=assignment.section,
        is_active=assignment.is_active,
    )


@router.get("/assignments", response_model=List[TeacherAssignmentResponse])
def list_assignments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    rows = (
        db.query(TeacherAssignment)
        .options(
            joinedload(TeacherAssignment.teacher).joinedload(User.teacher_profile),
            joinedload(TeacherAssignment.subject),
        )
        .filter(TeacherAssignment.department_id == current_user.department_id, TeacherAssignment.is_active == True)
        .order_by(TeacherAssignment.semester, TeacherAssignment.section)
        .all()
    )
    return [
        TeacherAssignmentResponse(
            id=a.id,
            teacher_id=a.teacher_id,
            teacher_name=a.teacher.teacher_profile.name if a.teacher and a.teacher.teacher_profile else (a.teacher.email if a.teacher else None),
            department_id=a.department_id,
            subject_id=a.subject_id,
            subject_name=a.subject.name if a.subject else None,
            subject_code=a.subject.code if a.subject else None,
            semester=a.semester,
            section=a.section,
            is_active=a.is_active,
        )
        for a in rows
    ]


@router.delete("/assignments/{assignment_id}")
def delete_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    a = db.query(TeacherAssignment).filter(
        TeacherAssignment.id == assignment_id, TeacherAssignment.department_id == current_user.department_id
    ).first()
    if not a:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")
    a.is_active = False
    log_audit(db, current_user.id, "remove_teacher_assignment", "TeacherAssignment", str(a.id))
    db.commit()
    return {"message": "Assignment removed"}


# ── Students ──

@router.post("/students", response_model=StudentCreationResponse)
def create_student(
    request: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    existing_usn = db.query(StudentProfile).filter(StudentProfile.usn == request.usn).first()
    if existing_usn:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="USN already exists")

    existing_user = db.query(User).filter(User.email == request.usn).first()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User login ID (USN) already exists")

    temp_password = None
    if request.generate_demo_password:
        if not settings.DEMO_MODE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo student provisioning is disabled in this environment",
            )
        temp_password = generate_temporary_password()
        hashed_password = get_password_hash(temp_password)
    else:
        if not request.initial_password or not request.initial_password.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Initial password cannot be empty for production provisioning",
            )
        ok, msg = validate_password_policy(request.initial_password)
        if not ok:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=msg)
        hashed_password = get_password_hash(request.initial_password)

    student_user = User(
        email=request.usn,
        full_name=request.name,
        password_hash=hashed_password,
        role=UserRole.student,
        department_id=current_user.department_id,
        is_active=True,
        must_change_password=True,
    )
    db.add(student_user)
    db.flush()

    student_profile = StudentProfile(
        user_id=student_user.id,
        usn=request.usn,
        name=request.name,
        current_semester=request.current_semester,
        current_section=request.current_section.upper(),
        status=StudentStatus.active,
    )
    db.add(student_profile)
    log_audit(
        db,
        current_user.id,
        "create_student",
        "User",
        str(student_user.id),
        new_value={"usn": request.usn, "department_id": current_user.department_id},
    )
    db.commit()
    db.refresh(student_user)
    db.refresh(student_profile)

    return StudentCreationResponse(
        student=StudentResponse(
            id=student_user.id,
            is_active=student_user.is_active,
            department_id=student_user.department_id,
            profile=StudentProfileResponse.model_validate(student_profile),
            created_at=student_user.created_at,
        ),
        temporary_password=temp_password,
    )


@router.post("/students/import-csv")
async def import_students_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    """Bulk import students via CSV with columns: usn, name, semester, section, initial_password."""
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV file exceeds 2 MB limit.")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"usn", "name", "semester", "section"}
    if not reader.fieldnames or not required_cols.issubset({c.strip().lower() for c in reader.fieldnames}):
        raise HTTPException(
            status_code=400,
            detail="CSV must include columns: usn, name, semester, section (optional: initial_password).",
        )

    created = 0
    errors = []
    for idx, row in enumerate(reader, start=2):
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        usn = norm.get("usn", "").upper()
        name = norm.get("name", "")
        sem_raw = norm.get("semester", "")
        section = norm.get("section", "").upper()
        pwd = norm.get("initial_password", "")

        if not usn or not name or not sem_raw or not section:
            errors.append({"row": idx, "usn": usn, "error": "Missing required field(s)."})
            continue
        try:
            semester = int(sem_raw)
            if semester < 1 or semester > 10:
                raise ValueError()
        except ValueError:
            errors.append({"row": idx, "usn": usn, "error": "Semester must be an integer between 1 and 10."})
            continue
        if len(section) > 10:
            errors.append({"row": idx, "usn": usn, "error": "Section exceeds 10 characters."})
            continue

        if pwd:
            ok, msg = validate_password_policy(pwd)
            if not ok:
                errors.append({"row": idx, "usn": usn, "error": msg})
                continue
        else:
            pwd = generate_temporary_password()

        if db.query(StudentProfile).filter(StudentProfile.usn == usn).first() or db.query(User).filter(User.email == usn).first():
            errors.append({"row": idx, "usn": usn, "error": "USN already exists."})
            continue

        user = User(
            email=usn,
            full_name=name,
            password_hash=get_password_hash(pwd),
            role=UserRole.student,
            department_id=current_user.department_id,
            is_active=True,
            must_change_password=True,
        )
        db.add(user)
        db.flush()
        db.add(
            StudentProfile(
                user_id=user.id,
                usn=usn,
                name=name,
                current_semester=semester,
                current_section=section,
                status=StudentStatus.active,
            )
        )
        created += 1

    log_audit(
        db,
        current_user.id,
        "bulk_import_students",
        "StudentProfile",
        str(current_user.department_id),
        new_value={"created": created, "error_count": len(errors)},
    )
    db.commit()
    return {"created": created, "errors": errors}


@router.get("/students", response_model=List[StudentResponse])
def list_students(
    semester: Optional[int] = Query(None, ge=1, le=10),
    section: Optional[str] = Query(None, max_length=10),
    usn: Optional[str] = Query(None, max_length=50),
    search: Optional[str] = Query(None, max_length=100),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    query = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .join(StudentProfile)
        .filter(
            User.role == UserRole.student,
            User.department_id == current_user.department_id,
            StudentProfile.status == StudentStatus.active,
        )
    )
    if semester:
        query = query.filter(StudentProfile.current_semester == semester)
    if section:
        query = query.filter(StudentProfile.current_section == section.strip().upper())
    if usn:
        query = query.filter(StudentProfile.usn.ilike(f"%{usn.strip()}%"))
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter((StudentProfile.name.ilike(pattern)) | (StudentProfile.usn.ilike(pattern)))

    students = query.order_by(StudentProfile.usn).offset(offset).limit(limit).all()
    return [
        StudentResponse(
            id=s.id,
            is_active=s.is_active,
            department_id=s.department_id,
            profile=StudentProfileResponse.model_validate(s.student_profile) if s.student_profile else None,
            created_at=s.created_at,
        )
        for s in students
    ]


@router.get("/students/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    student = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.id == student_id, User.role == UserRole.student)
        .first()
    )
    if not student or student.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    return StudentResponse(
        id=student.id,
        is_active=student.is_active,
        department_id=student.department_id,
        profile=StudentProfileResponse.model_validate(student.student_profile) if student.student_profile else None,
        created_at=student.created_at,
    )


@router.patch("/students/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    request: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    student = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.id == student_id, User.role == UserRole.student)
        .first()
    )
    if not student or student.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    old_data = {}
    new_data = {}
    if student.student_profile:
        old_data = {
            "current_semester": student.student_profile.current_semester,
            "current_section": student.student_profile.current_section,
            "name": student.student_profile.name,
        }
        if request.name is not None:
            student.student_profile.name = request.name
            student.full_name = request.name
            new_data["name"] = request.name
        if request.current_semester is not None:
            student.student_profile.current_semester = request.current_semester
            new_data["current_semester"] = request.current_semester
        if request.current_section is not None:
            student.student_profile.current_section = request.current_section.upper()
            new_data["current_section"] = request.current_section.upper()

    log_audit(db, current_user.id, "update_student", "User", str(student.id), old_value=old_data, new_value=new_data)
    db.commit()
    db.refresh(student)

    return StudentResponse(
        id=student.id,
        is_active=student.is_active,
        department_id=student.department_id,
        profile=StudentProfileResponse.model_validate(student.student_profile) if student.student_profile else None,
        created_at=student.created_at,
    )


@router.post("/students/{student_id}/reset-password")
def reset_student_password(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    student = db.query(User).filter(User.id == student_id, User.role == UserRole.student).first()
    if not student or student.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    temp_password = generate_temporary_password()
    student.password_hash = get_password_hash(temp_password)
    student.must_change_password = True
    revoke_all_user_sessions(db, student)

    log_audit(
        db, current_user.id, "reset_student_password", "User", str(student.id), new_value={"must_change_password": True}
    )
    db.commit()
    return {"message": "Password reset successfully", "temporary_password": temp_password}


# ── Cross-Department Transfers (Receiving HOD Approval Required) ──

@router.post("/students/{student_id}/transfer")
def transfer_student(
    student_id: int,
    request: StudentTransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    student = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.id == student_id, User.role == UserRole.student)
        .first()
    )
    if not student or student.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    target_dept = db.query(Department).filter(Department.id == request.to_department_id).first()
    if not target_dept:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target department not found")

    profile = student.student_profile
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile missing")

    if request.to_department_id == student.department_id:
        # Same-department semester/section change applies immediately
        transfer = StudentTransfer(
            student_id=profile.id,
            from_department_id=student.department_id,
            to_department_id=request.to_department_id,
            from_semester=profile.current_semester,
            to_semester=request.to_semester,
            from_section=profile.current_section,
            to_section=request.to_section,
            transferred_by=current_user.id,
            reason=request.reason,
            status=TransferStatus.approved,
            approved_by=current_user.id,
            decided_at=datetime.now(timezone.utc),
        )
        profile.current_semester = request.to_semester
        profile.current_section = request.to_section
        db.add(transfer)
        log_audit(db, current_user.id, "transfer_student_internal", "User", str(student.id))
        db.commit()
        return {"message": "Student moved within department", "status": "approved", "transfer_id": transfer.id}

    existing_pending = db.query(StudentTransfer).filter(
        StudentTransfer.student_id == profile.id,
        StudentTransfer.status == TransferStatus.pending,
    ).first()
    if existing_pending:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending transfer request already exists for this student.",
        )

    transfer = StudentTransfer(
        student_id=profile.id,
        from_department_id=student.department_id,
        to_department_id=request.to_department_id,
        from_semester=profile.current_semester,
        to_semester=request.to_semester,
        from_section=profile.current_section,
        to_section=request.to_section,
        transferred_by=current_user.id,
        reason=request.reason,
        status=TransferStatus.pending,
    )
    db.add(transfer)
    db.flush()

    log_audit(
        db,
        current_user.id,
        "request_student_transfer",
        "StudentTransfer",
        str(transfer.id),
        old_value={"dept": transfer.from_department_id},
        new_value={"dept": transfer.to_department_id, "status": "pending"},
        reason=request.reason,
    )
    db.commit()
    return {
        "message": "Transfer request submitted. Waiting for receiving HOD approval.",
        "status": "pending",
        "transfer_id": transfer.id,
    }


@router.get("/transfers", response_model=List[StudentTransferResponse])
def list_transfers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    rows = (
        db.query(StudentTransfer)
        .options(joinedload(StudentTransfer.student))
        .filter(
            (StudentTransfer.to_department_id == current_user.department_id)
            | (StudentTransfer.from_department_id == current_user.department_id)
        )
        .order_by(StudentTransfer.created_at.desc())
        .all()
    )
    return [
        StudentTransferResponse(
            id=t.id,
            student_id=t.student_id,
            student_name=t.student.name if t.student else None,
            student_usn=t.student.usn if t.student else None,
            from_department_id=t.from_department_id,
            to_department_id=t.to_department_id,
            from_semester=t.from_semester,
            to_semester=t.to_semester,
            from_section=t.from_section,
            to_section=t.to_section,
            status=t.status.value,
            reason=t.reason,
            decision_comment=t.decision_comment,
            transferred_at=t.transferred_at,
            decided_at=t.decided_at,
        )
        for t in rows
    ]


@router.post("/transfers/{transfer_id}/approve")
def approve_transfer(
    transfer_id: int,
    body: TransferDecisionRequest = TransferDecisionRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    transfer = (
        db.query(StudentTransfer)
        .options(joinedload(StudentTransfer.student).joinedload(StudentProfile.user))
        .filter(StudentTransfer.id == transfer_id)
        .first()
    )
    if not transfer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer request not found")
    if transfer.to_department_id != current_user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the receiving department's HOD can approve this transfer.",
        )
    if transfer.status != TransferStatus.pending:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transfer request already decided")

    profile = transfer.student
    student_user = profile.user if profile else None
    if not profile or not student_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student record missing")

    student_user.department_id = transfer.to_department_id
    profile.current_semester = transfer.to_semester
    profile.current_section = transfer.to_section
    transfer.status = TransferStatus.approved
    transfer.approved_by = current_user.id
    transfer.decided_at = datetime.now(timezone.utc)
    transfer.decision_comment = body.comment

    log_audit(
        db,
        current_user.id,
        "approve_student_transfer",
        "StudentTransfer",
        str(transfer.id),
        old_value={"dept": transfer.from_department_id},
        new_value={"dept": transfer.to_department_id, "status": "approved"},
        reason=body.comment,
    )
    db.commit()
    return {"message": "Student transfer approved", "status": "approved"}


@router.post("/transfers/{transfer_id}/reject")
def reject_transfer(
    transfer_id: int,
    body: TransferDecisionRequest = TransferDecisionRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    transfer = db.query(StudentTransfer).filter(StudentTransfer.id == transfer_id).first()
    if not transfer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer request not found")
    if transfer.to_department_id != current_user.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the receiving department's HOD can reject this transfer.",
        )
    if transfer.status != TransferStatus.pending:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transfer request already decided")

    transfer.status = TransferStatus.rejected
    transfer.approved_by = current_user.id
    transfer.decided_at = datetime.now(timezone.utc)
    transfer.decision_comment = body.comment

    log_audit(
        db,
        current_user.id,
        "reject_student_transfer",
        "StudentTransfer",
        str(transfer.id),
        new_value={"status": "rejected"},
        reason=body.comment,
    )
    db.commit()
    return {"message": "Student transfer rejected", "status": "rejected"}


@router.post("/students/{student_id}/remove")
def remove_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.hod.value)),
):
    student = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.id == student_id, User.role == UserRole.student)
        .first()
    )
    if not student or student.department_id != current_user.department_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    profile = student.student_profile
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile missing")

    attendance_count = db.query(AttendanceRecord).filter(AttendanceRecord.student_id == profile.id).count()
    if attendance_count == 0:
        db.delete(profile)
        db.delete(student)
        action = "hard_delete_student"
    else:
        profile.status = StudentStatus.removed
        student.is_active = False
        revoke_all_user_sessions(db, student)
        action = "soft_remove_student"

    log_audit(db, current_user.id, action, "User", str(student.id), old_value={"active": True}, new_value={"active": False})
    db.commit()
    return {"message": f"Student {action.replace('_', ' ')} successfully"}
