"""
Analytics service with:
- Bunk meter (classes missable while staying >= 75%, never negative; classes needed when below)
- Subject-wise attendance breakdown
- Support for present, late, excused, absent statuses
- Aggregated SQL queries (zero N+1 queries)
"""
import math
from datetime import date
from typing import Optional

from sqlalchemy import and_, case, func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.department import Department
from app.models.session import ClassSession, SessionStatus
from app.models.student import StudentProfile
from app.models.subject import Subject


def _is_attended_expr():
    return AttendanceRecord.status.in_(
        [AttendanceStatus.present, AttendanceStatus.late, AttendanceStatus.excused]
    )


def compute_bunk_meter(attended: int, total: int, target_percent: float = 75.0) -> tuple[int, int]:
    """
    Returns (can_miss, must_attend).
    - can_miss >= 0: max future classes student can miss while staying >= target_percent.
    - must_attend >= 0: consecutive future classes student must attend to reach >= target_percent.
    """
    if total <= 0:
        return 0, 0
    ratio = target_percent / 100.0
    if ratio <= 0:
        return 0, 0
    if attended / total >= ratio:
        # attended / (total + x) >= ratio  =>  x <= attended/ratio - total
        can_miss = math.floor((attended / ratio) - total + 1e-9)
        return max(0, can_miss), 0
    # (attended + y) / (total + y) >= ratio  =>  y >= (ratio*total - attended) / (1 - ratio)
    if ratio >= 1.0:
        return 0, 0
    must_attend = math.ceil((ratio * total - attended) / (1.0 - ratio) - 1e-9)
    return 0, max(0, must_attend)


class AnalyticsService:
    def _calc_percentage(self, present: int, total: int) -> float:
        if total == 0:
            return 0.0
        return round((present / total) * 100, 2)

    def get_student_analytics(self, db: Session, student_id: int):
        student = db.query(StudentProfile).filter(StudentProfile.id == student_id).first()

        rows = (
            db.query(AttendanceRecord, ClassSession, Subject)
            .join(ClassSession, ClassSession.id == AttendanceRecord.session_id)
            .outerjoin(Subject, Subject.id == func.coalesce(AttendanceRecord.subject_id, ClassSession.subject_id))
            .filter(
                AttendanceRecord.student_id == student_id,
                ClassSession.status == SessionStatus.submitted,
            )
            .order_by(ClassSession.date.desc(), ClassSession.period_number.desc(), ClassSession.id.desc())
            .all()
        )

        total = len(rows)
        present_exact = sum(1 for r, _, _ in rows if r.status == AttendanceStatus.present)
        late_count = sum(1 for r, _, _ in rows if r.status == AttendanceStatus.late)
        excused_count = sum(1 for r, _, _ in rows if r.status == AttendanceStatus.excused)
        absent_count = sum(1 for r, _, _ in rows if r.status == AttendanceStatus.absent)
        attended = present_exact + late_count + excused_count

        target = settings.SHORTAGE_THRESHOLD_PERCENT
        can_miss, must_attend = compute_bunk_meter(attended, total, target)

        # Subject-wise aggregation
        subject_map: dict[Optional[int], dict] = {}
        history = []
        for r, s, subj in rows:
            sid = subj.id if subj else None
            sname = subj.name if subj else "General Class"
            scode = subj.code if subj else None
            if sid not in subject_map:
                subject_map[sid] = {
                    "subject_id": sid,
                    "subject_name": sname,
                    "subject_code": scode,
                    "total": 0,
                    "attended": 0,
                    "absent": 0,
                }
            subject_map[sid]["total"] += 1
            if r.status in (AttendanceStatus.present, AttendanceStatus.late, AttendanceStatus.excused):
                subject_map[sid]["attended"] += 1
            else:
                subject_map[sid]["absent"] += 1

            history.append(
                {
                    "id": r.id,
                    "date": s.date,
                    "status": r.status.value,
                    "marking_method": r.marking_method.value,
                    "session_id": r.session_id,
                    "subject_id": sid,
                    "subject_name": sname,
                    "period_number": s.period_number or 1,
                }
            )

        subject_breakdown = []
        for info in sorted(subject_map.values(), key=lambda x: x["subject_name"]):
            cm, ma = compute_bunk_meter(info["attended"], info["total"], target)
            subject_breakdown.append(
                {
                    "subject_id": info["subject_id"],
                    "subject_name": info["subject_name"],
                    "subject_code": info["subject_code"],
                    "total_classes": info["total"],
                    "present_count": info["attended"],
                    "absent_count": info["absent"],
                    "attendance_percentage": self._calc_percentage(info["attended"], info["total"]),
                    "can_miss": cm,
                    "must_attend": ma,
                }
            )

        return {
            "student_name": student.name if student else None,
            "usn": student.usn if student else None,
            "semester": student.current_semester if student else None,
            "section": student.current_section if student else None,
            "total_classes": total,
            "present_count": attended,
            "absent_count": absent_count,
            "late_count": late_count,
            "excused_count": excused_count,
            "attendance_percentage": self._calc_percentage(attended, total),
            "can_miss": can_miss,
            "must_attend": must_attend,
            "subject_breakdown": subject_breakdown,
            "history": history,
        }

    def _get_trend(self, db: Session, base_filter):
        attended_expr = _is_attended_expr()
        trend_query = (
            db.query(
                ClassSession.date,
                func.count(AttendanceRecord.id).label("total"),
                func.sum(case((attended_expr, 1), else_=0)).label("present"),
            )
            .join(AttendanceRecord, AttendanceRecord.session_id == ClassSession.id)
            .filter(base_filter)
            .group_by(ClassSession.date)
            .order_by(ClassSession.date)
            .all()
        )
        return [
            {
                "date": d,
                "present_count": int(present or 0),
                "absent_count": int(total - (present or 0)),
            }
            for d, total, present in trend_query
        ]

    def _get_student_stats(self, db: Session, base_filter):
        attended_expr = _is_attended_expr()
        stats_query = (
            db.query(
                StudentProfile.id,
                StudentProfile.usn,
                StudentProfile.name,
                func.count(AttendanceRecord.id).label("total"),
                func.sum(case((attended_expr, 1), else_=0)).label("present"),
                func.sum(case((AttendanceRecord.status == AttendanceStatus.late, 1), else_=0)).label("late"),
                func.sum(case((AttendanceRecord.status == AttendanceStatus.excused, 1), else_=0)).label("excused"),
            )
            .join(AttendanceRecord, AttendanceRecord.student_id == StudentProfile.id)
            .join(ClassSession, ClassSession.id == AttendanceRecord.session_id)
            .filter(base_filter)
            .group_by(StudentProfile.id, StudentProfile.usn, StudentProfile.name)
            .order_by(StudentProfile.name)
            .all()
        )
        return [
            {
                "student_id": sid,
                "usn": usn or "N/A",
                "name": name or "N/A",
                "total_classes": int(total or 0),
                "present_count": int(present or 0),
                "absent_count": int((total or 0) - (present or 0)),
                "late_count": int(late or 0),
                "excused_count": int(excused or 0),
                "attendance_percentage": self._calc_percentage(int(present or 0), int(total or 0)),
            }
            for sid, usn, name, total, present, late, excused in stats_query
        ]

    def _get_overall_stats(self, db: Session, base_filter):
        attended_expr = _is_attended_expr()
        res = (
            db.query(
                func.count(ClassSession.id.distinct()).label("total_sessions"),
                func.count(AttendanceRecord.id).label("total_records"),
                func.sum(case((attended_expr, 1), else_=0)).label("present"),
            )
            .select_from(ClassSession)
            .join(AttendanceRecord, AttendanceRecord.session_id == ClassSession.id)
            .filter(base_filter)
            .first()
        )
        total_sessions = int(res.total_sessions or 0)
        total_records = int(res.total_records or 0)
        present = int(res.present or 0)
        return total_sessions, total_records, present, total_records - present

    def get_teacher_analytics(
        self, db: Session, teacher_id: int, from_date: Optional[date] = None, to_date: Optional[date] = None
    ):
        base_filter = and_(
            ClassSession.teacher_id == teacher_id,
            ClassSession.status == SessionStatus.submitted,
        )
        if from_date:
            base_filter = and_(base_filter, ClassSession.date >= from_date)
        if to_date:
            base_filter = and_(base_filter, ClassSession.date <= to_date)

        total_sessions, total_records, present, absent = self._get_overall_stats(db, base_filter)
        return {
            "total_sessions": total_sessions,
            "total_records": total_records,
            "present_count": present,
            "absent_count": absent,
            "attendance_percentage": self._calc_percentage(present, total_records),
            "student_stats": self._get_student_stats(db, base_filter),
            "trend": self._get_trend(db, base_filter),
        }

    def get_hod_analytics(
        self, db: Session, department_id: int, from_date: Optional[date] = None, to_date: Optional[date] = None
    ):
        base_filter = and_(
            ClassSession.department_id == department_id,
            ClassSession.status == SessionStatus.submitted,
        )
        if from_date:
            base_filter = and_(base_filter, ClassSession.date >= from_date)
        if to_date:
            base_filter = and_(base_filter, ClassSession.date <= to_date)

        total_sessions, total_records, present, absent = self._get_overall_stats(db, base_filter)
        attended_expr = _is_attended_expr()

        sec_query = (
            db.query(
                ClassSession.semester,
                ClassSession.section,
                func.count(AttendanceRecord.id).label("total"),
                func.sum(case((attended_expr, 1), else_=0)).label("present"),
            )
            .join(AttendanceRecord, AttendanceRecord.session_id == ClassSession.id)
            .filter(base_filter)
            .group_by(ClassSession.semester, ClassSession.section)
            .all()
        )
        section_stats = [
            {
                "semester": sem,
                "section": sec,
                "total_classes": int(total or 0),
                "present_count": int(p_count or 0),
                "absent_count": int((total or 0) - (p_count or 0)),
                "attendance_percentage": self._calc_percentage(int(p_count or 0), int(total or 0)),
            }
            for sem, sec, total, p_count in sec_query
        ]

        return {
            "total_sessions": total_sessions,
            "total_records": total_records,
            "present_count": present,
            "absent_count": absent,
            "attendance_percentage": self._calc_percentage(present, total_records),
            "section_stats": section_stats,
            "student_stats": self._get_student_stats(db, base_filter),
            "trend": self._get_trend(db, base_filter),
        }

    def get_admin_analytics(
        self, db: Session, from_date: Optional[date] = None, to_date: Optional[date] = None
    ):
        base_filter = ClassSession.status == SessionStatus.submitted
        if from_date:
            base_filter = and_(base_filter, ClassSession.date >= from_date)
        if to_date:
            base_filter = and_(base_filter, ClassSession.date <= to_date)

        total_sessions, total_records, present, absent = self._get_overall_stats(db, base_filter)
        attended_expr = _is_attended_expr()

        dep_query = (
            db.query(
                Department.id,
                Department.name,
                func.count(ClassSession.id.distinct()).label("sessions"),
                func.count(AttendanceRecord.id).label("total"),
                func.sum(case((attended_expr, 1), else_=0)).label("present"),
            )
            .select_from(Department)
            .outerjoin(ClassSession, and_(ClassSession.department_id == Department.id, base_filter))
            .outerjoin(AttendanceRecord, AttendanceRecord.session_id == ClassSession.id)
            .group_by(Department.id, Department.name)
            .all()
        )
        department_stats = [
            {
                "department_id": did,
                "department_name": name,
                "total_sessions": int(s_count or 0),
                "present_count": int(p_count or 0),
                "absent_count": int((total or 0) - (p_count or 0)),
                "attendance_percentage": self._calc_percentage(int(p_count or 0), int(total or 0)),
            }
            for did, name, s_count, total, p_count in dep_query
        ]

        return {
            "total_departments_active": len(department_stats),
            "total_sessions": total_sessions,
            "total_records": total_records,
            "present_count": present,
            "absent_count": absent,
            "attendance_percentage": self._calc_percentage(present, total_records),
            "department_stats": department_stats,
            "trend": self._get_trend(db, base_filter),
        }

    def check_and_notify_shortage(self, db: Session, session_id: int) -> int:
        """Create shortage notifications for students in a submitted session who fell below 75%."""
        from app.models.notification import Notification

        records = (
            db.query(AttendanceRecord)
            .options(joinedload(AttendanceRecord.student))
            .filter(AttendanceRecord.session_id == session_id)
            .all()
        )
        if not records:
            return 0

        student_ids = [r.student_id for r in records]
        attended_expr = _is_attended_expr()
        agg = (
            db.query(
                AttendanceRecord.student_id,
                func.count(AttendanceRecord.id).label("total"),
                func.sum(case((attended_expr, 1), else_=0)).label("attended"),
            )
            .join(ClassSession, ClassSession.id == AttendanceRecord.session_id)
            .filter(
                AttendanceRecord.student_id.in_(student_ids),
                ClassSession.status == SessionStatus.submitted,
            )
            .group_by(AttendanceRecord.student_id)
            .all()
        )
        profile_map = {r.student_id: r.student for r in records if r.student}
        created = 0
        threshold = settings.SHORTAGE_THRESHOLD_PERCENT
        for sid, total, attended in agg:
            if not total:
                continue
            pct = (int(attended or 0) / int(total)) * 100
            if pct < threshold:
                profile = profile_map.get(sid)
                if not profile:
                    continue
                _, must_attend = compute_bunk_meter(int(attended or 0), int(total), threshold)
                db.add(
                    Notification(
                        recipient_user_id=profile.user_id,
                        notification_type="low_attendance",
                        title="Attendance below 75%",
                        message=(
                            f"Your overall attendance is {pct:.1f}%. "
                            f"Attend the next {must_attend} class(es) to get back to 75%."
                        ),
                    )
                )
                created += 1
        return created


analytics_service = AnalyticsService()
