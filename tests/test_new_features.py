"""
Comprehensive tests for Phases 2, 3, and 5 fixes and features.
"""
from unittest.mock import patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash, validate_password_policy
from app.main import app
from app.models.department import Department
from app.models.face import FaceEmbedding
from app.models.student import StudentProfile, StudentStatus
from app.models.teacher import TeacherProfile
from app.models.user import User, UserRole
from app.services.analytics_service import compute_bunk_meter
from app.services.face_service import match_faces_one_to_one
from app.services.report_service import escape_csv_cell, report_service


@pytest.fixture
def client(db_session: Session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def env_data(db_session: Session):
    d1 = Department(name="Computer Science", code="CSE_N")
    d2 = Department(name="Electronics", code="ECE_N")
    db_session.add_all([d1, d2])
    db_session.commit()

    admin = User(
        email="n_admin@test.edu",
        password_hash=get_password_hash("StrongAdm1!@"),
        role=UserRole.primary_admin,
        is_active=True,
        must_change_password=False,
    )
    hod1 = User(
        email="n_hod1@test.edu",
        password_hash=get_password_hash("StrongHod1!@"),
        role=UserRole.hod,
        department_id=d1.id,
        is_active=True,
        must_change_password=False,
    )
    hod2 = User(
        email="n_hod2@test.edu",
        password_hash=get_password_hash("StrongHod2!@"),
        role=UserRole.hod,
        department_id=d2.id,
        is_active=True,
        must_change_password=False,
    )
    teacher = User(
        email="EMP_N1",
        password_hash=get_password_hash("StrongTch1!@"),
        role=UserRole.teacher,
        department_id=d1.id,
        is_active=True,
        must_change_password=False,
    )
    s_user = User(
        email="USN_N1",
        password_hash=get_password_hash("StrongStu1!@"),
        role=UserRole.student,
        department_id=d1.id,
        is_active=True,
        must_change_password=False,
    )
    db_session.add_all([admin, hod1, hod2, teacher, s_user])
    db_session.commit()

    t_prof = TeacherProfile(user_id=teacher.id, employee_id="EMP_N1", name="Prof. Anita")
    s_prof = StudentProfile(
        user_id=s_user.id, usn="USN_N1", name="Asha Rao", current_semester=5, current_section="A", status=StudentStatus.active
    )
    db_session.add_all([t_prof, s_prof])
    db_session.commit()

    def hdr(u):
        tok = create_access_token(u.id, u.role.value, u.department_id, u.token_version or 0)
        return {"Authorization": f"Bearer {tok}"}

    return {
        "d1": d1, "d2": d2,
        "admin": admin, "hod1": hod1, "hod2": hod2,
        "teacher": teacher, "t_prof": t_prof,
        "s_user": s_user, "s_prof": s_prof,
        "h_admin": hdr(admin), "h_hod1": hdr(hod1), "h_hod2": hdr(hod2),
        "h_teacher": hdr(teacher), "h_student": hdr(s_user),
    }


def _make_jpeg(w=160, h=160) -> bytes:
    img = np.full((h, w, 3), 120, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


# ── Phase 2: Security ──

def test_weak_jwt_secret_refused():
    for bad in ["", "CHANGE-ME-IN-PRODUCTION", "too-short"]:
        s = Settings(JWT_SECRET_KEY=bad, APP_ENV="production", COOKIE_SECURE=True)
        with pytest.raises(RuntimeError):
            s.validate_startup_secrets()


def test_refresh_rotation_and_csrf_and_logout(client: TestClient, env_data):
    r_login = client.post("/auth/login", json={"login_id": "n_admin@test.edu", "password": "StrongAdm1!@"})
    assert r_login.status_code == 200
    csrf = r_login.json()["csrf_token"]
    old_refresh = client.cookies.get("refresh_token")
    assert old_refresh

    # Missing CSRF rejected
    r_bad = client.post("/auth/refresh")
    assert r_bad.status_code == 403

    # Valid refresh rotates cookie
    r_ref = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r_ref.status_code == 200
    new_refresh = client.cookies.get("refresh_token")
    assert new_refresh and new_refresh != old_refresh
    new_access = r_ref.json()["access_token"]

    # Logout revokes tokens
    r_out = client.post("/auth/logout")
    assert r_out.status_code == 200
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 401


def test_password_policy_strength():
    assert not validate_password_policy("short1!")[0]
    assert not validate_password_policy("Password123")[0]
    assert not validate_password_policy("password123!")[0]
    assert validate_password_policy("StrongPass99!")[0]


def test_hod_reset_teacher_and_student_password(client: TestClient, env_data, db_session):
    r_t = client.post(f"/hod/teachers/{env_data['teacher'].id}/reset-password", headers=env_data["h_hod1"])
    assert r_t.status_code == 200
    assert "temporary_password" in r_t.json()

    r_s = client.post(f"/hod/students/{env_data['s_user'].id}/reset-password", headers=env_data["h_hod1"])
    assert r_s.status_code == 200
    assert "temporary_password" in r_s.json()

    # Cross-department HOD blocked
    r_cross = client.post(f"/hod/students/{env_data['s_user'].id}/reset-password", headers=env_data["h_hod2"])
    assert r_cross.status_code == 404


def test_transfer_requires_receiving_hod_approval(client: TestClient, env_data):
    r_req = client.post(
        f"/hod/students/{env_data['s_user'].id}/transfer",
        json={"to_department_id": env_data["d2"].id, "to_semester": 5, "to_section": "B", "reason": "Move"},
        headers=env_data["h_hod1"],
    )
    assert r_req.status_code == 200
    tid = r_req.json()["transfer_id"]
    assert r_req.json()["status"] == "pending"

    # Sending HOD cannot self-approve
    assert client.post(f"/hod/transfers/{tid}/approve", headers=env_data["h_hod1"]).status_code == 403

    # Receiving HOD can reject or approve
    r_app = client.post(f"/hod/transfers/{tid}/approve", headers=env_data["h_hod2"])
    assert r_app.status_code == 200


def test_hod_can_list_departments(client: TestClient, env_data):
    r = client.get("/hod/departments", headers=env_data["h_hod1"])
    assert r.status_code == 200
    assert len(r.json()) >= 2


def test_csv_formula_escape_and_unicode_pdf():
    assert escape_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert escape_csv_cell("+1+1") == "'+1+1"
    assert escape_csv_cell("-2") == "'-2"
    assert escape_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert escape_csv_cell("Asha") == "Asha"

    pdf_bytes = report_service.generate_teacher_pdf(
        {
            "total_sessions": 1,
            "total_records": 1,
            "present_count": 1,
            "absent_count": 0,
            "attendance_percentage": 100.0,
            "student_stats": [
                {
                    "usn": "1CS001",
                    "name": "José Müller — आशा",
                    "total_classes": 1,
                    "present_count": 1,
                    "absent_count": 0,
                    "attendance_percentage": 100.0,
                }
            ],
        },
        "All Time",
    )
    assert pdf_bytes.startswith(b"%PDF")


def test_teacher_assignment_enforced(client: TestClient, env_data):
    # Create assignment for Sem 5 Sec A
    r_assign = client.post(
        "/hod/assignments",
        json={"teacher_id": env_data["teacher"].id, "semester": 5, "section": "A"},
        headers=env_data["h_hod1"],
    )
    assert r_assign.status_code == 201

    # Teacher cannot open unassigned Sem 3 Sec C
    r_block = client.post("/attendance/sessions", json={"semester": 3, "section": "C"}, headers=env_data["h_teacher"])
    assert r_block.status_code == 403

    # Teacher CAN open assigned Sem 5 Sec A
    r_ok = client.post("/attendance/sessions", json={"semester": 5, "section": "A"}, headers=env_data["h_teacher"])
    assert r_ok.status_code == 201


def test_recognize_frame_validation(client: TestClient, env_data):
    r_sess = client.post("/attendance/sessions", json={"semester": 5, "section": "A"}, headers=env_data["h_teacher"])
    sid = r_sess.json()["id"]

    # Bad MIME type rejected
    r_mime = client.post(
        f"/attendance/sessions/{sid}/recognize-frame",
        files={"frame": ("evil.txt", b"not an image", "text/plain")},
        headers=env_data["h_teacher"],
    )
    assert r_mime.status_code == 415

    # Too-small image rejected
    tiny = _make_jpeg(32, 32)
    r_small = client.post(
        f"/attendance/sessions/{sid}/recognize-frame",
        files={"frame": ("tiny.jpg", tiny, "image/jpeg")},
        headers=env_data["h_teacher"],
    )
    assert r_small.status_code == 422


def test_smtp_forgot_password_called(client: TestClient, env_data):
    with patch("app.api.auth.send_password_reset_email", return_value=True) as mock_send:
        r = client.post("/auth/forgot-password", json={"login_id": "n_admin@test.edu"})
        assert r.status_code == 200
        mock_send.assert_called_once()


# ── Phase 3: Trustworthy Face Attendance ──

def test_consent_opt_out_and_delete_face_data(client: TestClient, env_data, db_session):
    # Accept consent
    r_c = client.post(
        "/face/student/consent",
        json={"accepted": True, "consent_version": settings.BIOMETRIC_CONSENT_VERSION},
        headers=env_data["h_student"],
    )
    assert r_c.status_code == 200
    assert r_c.json()["face_opted_out"] is False

    # Add dummy embedding
    emb = [0.1] * 512
    db_session.add(FaceEmbedding(student_id=env_data["s_prof"].id, embedding=emb, model_name="test", is_active=True))
    db_session.commit()

    # Delete face data
    r_del = client.delete("/face/student/data", headers=env_data["h_student"])
    assert r_del.status_code == 200
    assert db_session.query(FaceEmbedding).filter(FaceEmbedding.student_id == env_data["s_prof"].id).count() == 0

    # Status shows opted out
    r_st = client.get("/face/student/status", headers=env_data["h_student"])
    assert r_st.json()["face_opted_out"] is True
    assert r_st.json()["face_registered"] is False


def test_reregister_requires_approval(client: TestClient, env_data):
    # Without approval, reregister returns 403
    jpg = _make_jpeg()
    files = [("frames", (f"f{i}.jpg", jpg, "image/jpeg")) for i in range(3)]
    r_deny = client.post("/face/student/reregister", files=files, headers=env_data["h_student"])
    assert r_deny.status_code == 403

    # Student submits request
    r_req = client.post(
        "/face/student/reregister-request",
        json={"reason": "Got new glasses"},
        headers=env_data["h_student"],
    )
    assert r_req.status_code == 200
    req_id = r_req.json()["id"]

    # Teacher approves
    r_app = client.post(f"/face/reregister-requests/{req_id}/approve", headers=env_data["h_teacher"])
    assert r_app.status_code == 200


def test_one_to_one_matching_and_uncertain_band():
    embs = [[1.0, 0.0], [0.0, 1.0], [0.5, 0.5]]
    scores = [
        {10: 0.80, 20: 0.55},  # Face 0 strongly matches student 10
        {10: 0.72, 20: 0.40},  # Face 1 also leans toward student 10, but 10 is already taken -> student 20 uncertain
        {10: 0.10, 20: 0.20},  # Face 2 unknown
    ]
    res = match_faces_one_to_one(embs, [], scores, threshold=0.45, uncertain_threshold=0.35)
    assert res[0]["student_id"] == 10 and res[0]["status"] == "recognized"
    assert res[1]["student_id"] == 20 and res[1]["status"] == "uncertain"
    assert res[2]["student_id"] is None and res[2]["status"] == "unknown"


# ── Phase 4/5: Bunk Meter, Features & Operations ──

def test_bunk_meter_math():
    assert compute_bunk_meter(0, 0) == (0, 0)
    # 18/20 = 90%: can miss 4 (18/24 = 75%)
    assert compute_bunk_meter(18, 20, 75.0) == (4, 0)
    # 15/20 = 75%: can miss 0
    assert compute_bunk_meter(15, 20, 75.0) == (0, 0)
    # 12/20 = 60%: need 12 more (24/32 = 75%)
    assert compute_bunk_meter(12, 20, 75.0) == (0, 12)


def test_subjects_periods_holidays_disputes_corrections(client: TestClient, env_data, db_session):
    # Subject
    r_sub = client.post("/subjects", json={"name": "Database Systems", "code": "CS501N", "semester": 5}, headers=env_data["h_hod1"])
    assert r_sub.status_code == 201
    subj_id = r_sub.json()["id"]

    # Timetable
    r_tt = client.post(
        "/timetable",
        json={
            "subject_id": subj_id,
            "teacher_user_id": env_data["teacher"].id,
            "semester": 5,
            "section": "A",
            "day_of_week": "Monday",
            "start_time": "09:00:00",
            "end_time": "10:00:00",
        },
        headers=env_data["h_hod1"],
    )
    assert r_tt.status_code == 201

    # Multiple periods same day
    s1 = client.post(
        "/attendance/sessions",
        json={"semester": 5, "section": "A", "subject_id": subj_id, "period_number": 1},
        headers=env_data["h_teacher"],
    )
    s2 = client.post(
        "/attendance/sessions",
        json={"semester": 5, "section": "A", "subject_id": subj_id, "period_number": 2},
        headers=env_data["h_teacher"],
    )
    assert s1.status_code == 201 and s2.status_code == 201

    # Mark late in period 1, submit both -> shortage alert for student (1/2 = 50%)
    client.patch(
        f"/attendance/sessions/{s1.json()['id']}/records/{env_data['s_prof'].id}",
        json={"status": "late"},
        headers=env_data["h_teacher"],
    )
    client.post(f"/attendance/sessions/{s1.json()['id']}/submit", headers=env_data["h_teacher"])
    client.post(f"/attendance/sessions/{s2.json()['id']}/submit", headers=env_data["h_teacher"])

    # Notifications created for < 75%
    notifs = client.get("/notifications", headers=env_data["h_student"]).json()
    assert any(n["notification_type"] == "low_attendance" for n in notifs)

    # Student analytics includes bunk meter and subject breakdown
    an = client.get("/analytics/student", headers=env_data["h_student"]).json()
    assert an["must_attend"] > 0
    assert an["can_miss"] == 0
    assert len(an["subject_breakdown"]) == 1
    assert an["subject_breakdown"][0]["subject_name"] == "Database Systems"

    # Student raises dispute for absent record in period 2
    p2_rec_id = client.get(f"/attendance/sessions/{s2.json()['id']}", headers=env_data["h_teacher"]).json()["records"][0]["id"]
    r_disp = client.post(
        "/disputes",
        json={"attendance_record_id": p2_rec_id, "reason": "I was seated in the back row."},
        headers=env_data["h_student"],
    )
    assert r_disp.status_code == 201
    r_res = client.post(
        f"/disputes/{r_disp.json()['id']}/resolve",
        json={"status": "approved", "comment": "Verified."},
        headers=env_data["h_teacher"],
    )
    assert r_res.status_code == 200

    # Post-day correction workflow
    r_corr = client.post(
        "/attendance/correction-requests",
        json={"attendance_record_id": p2_rec_id, "requested_status": "excused", "reason": "Medical leave approved"},
        headers=env_data["h_teacher"],
    )
    assert r_corr.status_code == 201
    r_capp = client.post(
        f"/attendance/correction-requests/{r_corr.json()['id']}/approve",
        json={"comment": "Approved by HOD"},
        headers=env_data["h_hod1"],
    )
    assert r_capp.status_code == 200

    # Holiday
    r_hol = client.post("/holidays", json={"date": "2026-08-15", "name": "Independence Day"}, headers=env_data["h_admin"])
    assert r_hol.status_code == 201
    assert len(client.get("/holidays", headers=env_data["h_student"]).json()) >= 1


def test_bulk_csv_student_import(client: TestClient, env_data):
    csv_body = (
        "usn,name,semester,section,initial_password\n"
        "IMP001,Ravi Kumar,5,A,StrongImp1!@\n"
        "IMP002,,5,A,StrongImp2!@\n"
        "IMP003,Meera Nair,99,A,StrongImp3!@\n"
    ).encode("utf-8")
    r = client.post(
        "/hod/students/import-csv",
        files={"file": ("students.csv", csv_body, "text/csv")},
        headers=env_data["h_hod1"],
    )
    assert r.status_code == 200
    data = r.json()
    assert data["created"] == 1
    assert len(data["errors"]) == 2


def test_audit_logs_and_db_readiness(client: TestClient, env_data):
    r_ready = client.get("/health/ready")
    assert r_ready.status_code == 200
    assert r_ready.json()["database"] == "reachable"

    r_audit = client.get("/admin/audit-logs", headers=env_data["h_admin"])
    assert r_audit.status_code == 200
    assert "items" in r_audit.json()
