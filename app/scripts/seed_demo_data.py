"""
Demo seed script.
- Runs ONLY when DEMO_MODE=true.
- Reads all credentials and emails from environment variables (zero hardcoded secrets).
"""
import os
import sys

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import get_password_hash, validate_password_policy
from app.models.department import Department
from app.models.student import StudentProfile, StudentStatus
from app.models.teacher import TeacherProfile
from app.models.user import User, UserRole


def seed_database() -> None:
    if not settings.DEMO_MODE:
        print("Refusing to seed demo data: set DEMO_MODE=true explicitly.")
        sys.exit(1)

    admin_email = os.getenv("DEMO_ADMIN_EMAIL")
    admin_password = os.getenv("DEMO_ADMIN_PASSWORD")
    hod_email = os.getenv("DEMO_HOD_EMAIL")
    hod_password = os.getenv("DEMO_HOD_PASSWORD")
    teacher_emp_id = os.getenv("DEMO_TEACHER_ID")
    teacher_password = os.getenv("DEMO_TEACHER_PASSWORD")
    student_usn = os.getenv("DEMO_STUDENT_USN")
    student_password = os.getenv("DEMO_STUDENT_PASSWORD")

    if not admin_email or not admin_password:
        print("DEMO_ADMIN_EMAIL and DEMO_ADMIN_PASSWORD must be set in environment.")
        sys.exit(1)

    for label, pwd in [
        ("DEMO_ADMIN_PASSWORD", admin_password),
        ("DEMO_HOD_PASSWORD", hod_password),
        ("DEMO_TEACHER_PASSWORD", teacher_password),
        ("DEMO_STUDENT_PASSWORD", student_password),
    ]:
        if pwd:
            ok, msg = validate_password_policy(pwd)
            if not ok:
                print(f"{label} rejected: {msg}")
                sys.exit(1)

    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == admin_email).first()
        if not admin:
            db.add(
                User(
                    email=admin_email,
                    full_name="Demo Admin",
                    password_hash=get_password_hash(admin_password),
                    role=UserRole.primary_admin,
                    must_change_password=False,
                    is_active=True,
                )
            )
            print(f"Created Admin: {admin_email}")

        dept = db.query(Department).filter(Department.code == "CSE").first()
        if not dept:
            dept = Department(name="Computer Science & Engineering", code="CSE")
            db.add(dept)
            db.flush()
            print("Created Department: CSE")

        if hod_email and hod_password and not db.query(User).filter(User.email == hod_email).first():
            db.add(
                User(
                    email=hod_email,
                    full_name="Demo HOD",
                    password_hash=get_password_hash(hod_password),
                    role=UserRole.hod,
                    department_id=dept.id,
                    must_change_password=False,
                    is_active=True,
                )
            )
            print(f"Created HOD: {hod_email}")

        if teacher_emp_id and teacher_password and not db.query(User).filter(User.email == teacher_emp_id).first():
            t_user = User(
                email=teacher_emp_id,
                full_name="Demo Teacher",
                password_hash=get_password_hash(teacher_password),
                role=UserRole.teacher,
                department_id=dept.id,
                must_change_password=False,
                is_active=True,
            )
            db.add(t_user)
            db.flush()
            db.add(TeacherProfile(user_id=t_user.id, employee_id=teacher_emp_id, name="Demo Teacher"))
            print(f"Created Teacher: {teacher_emp_id}")

        if student_usn and student_password and not db.query(User).filter(User.email == student_usn).first():
            s_user = User(
                email=student_usn,
                full_name="Demo Student",
                password_hash=get_password_hash(student_password),
                role=UserRole.student,
                department_id=dept.id,
                must_change_password=False,
                is_active=True,
            )
            db.add(s_user)
            db.flush()
            db.add(
                StudentProfile(
                    user_id=s_user.id,
                    usn=student_usn,
                    name="Demo Student",
                    current_semester=5,
                    current_section="A",
                    status=StudentStatus.active,
                )
            )
            print(f"Created Student: {student_usn}")

        db.commit()
        print("Demo seed complete.")
    except Exception as exc:
        db.rollback()
        print(f"Seed failed: {type(exc).__name__}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
