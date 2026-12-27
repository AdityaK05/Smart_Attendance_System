"""
Report generation service with:
- CSV formula-injection protection (escapes cells starting with =, +, -, @, tab, CR)
- Unicode TTF font support in PDFs (auto-discovers DejaVu Sans / Noto Sans / Arial)
"""
import csv
import io
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fpdf import FPDF

_DANGEROUS_CSV_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

_UNICODE_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def escape_csv_cell(value: Any) -> str:
    """Neutralizes spreadsheet formula injection in CSV exports."""
    if value is None:
        return ""
    s = str(value)
    if s.startswith(_DANGEROUS_CSV_PREFIXES):
        return f"'{s}"
    return s


def _safe_row(values: list[Any]) -> list[str]:
    return [escape_csv_cell(v) for v in values]


def _find_unicode_fonts() -> tuple[Optional[str], Optional[str]]:
    regular = None
    bold = None
    for path in _UNICODE_FONT_CANDIDATES:
        if os.path.exists(path):
            lower = path.lower()
            if ("bold" in lower or "bd.ttf" in lower) and bold is None:
                bold = path
            elif regular is None:
                regular = path
    return regular, bold


def _pdf_text(text: Any, has_unicode: bool) -> str:
    s = str(text if text is not None else "")
    if has_unicode:
        return s
    return s.encode("latin-1", errors="replace").decode("latin-1")


class ReportService:
    def _create_pdf_base(self, title: str, period_str: str) -> tuple[FPDF, str, bool]:
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        regular_font, bold_font = _find_unicode_fonts()
        if regular_font:
            font_family = "SmartUnicode"
            pdf.add_font(font_family, "", regular_font)
            if bold_font:
                pdf.add_font(font_family, "B", bold_font)
            else:
                pdf.add_font(font_family, "B", regular_font)
            has_unicode = True
        else:
            font_family = "Helvetica"
            has_unicode = False

        pdf.set_font(font_family, "B", 16)
        pdf.cell(0, 10, _pdf_text("SmartAttend Report", has_unicode), new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.set_font(font_family, "B", 13)
        pdf.cell(0, 8, _pdf_text(title, has_unicode), new_x="LMARGIN", new_y="NEXT", align="C")

        pdf.set_font(font_family, "", 10)
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        pdf.cell(0, 6, _pdf_text(f"Generated: {generated_at}", has_unicode), new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.cell(0, 6, _pdf_text(f"Period: {period_str}", has_unicode), new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.ln(5)
        return pdf, font_family, has_unicode

    # --- Student Reports ---
    def generate_student_csv(self, data: Dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(_safe_row(["Student Attendance Report"]))
        writer.writerow(_safe_row(["Total Classes", data.get("total_classes", 0)]))
        writer.writerow(_safe_row(["Present", data.get("present_count", 0)]))
        writer.writerow(_safe_row(["Absent", data.get("absent_count", 0)]))
        writer.writerow(_safe_row(["Percentage", f"{data.get('attendance_percentage', 0.0)}%"]))
        writer.writerow([])
        writer.writerow(_safe_row(["Date", "Status", "Session ID"]))
        for record in data.get("history", []):
            writer.writerow(_safe_row([record.get("date"), record.get("status"), record.get("session_id")]))
        return output.getvalue()

    def generate_student_pdf(self, data: Dict[str, Any]) -> bytes:
        pdf, font, uni = self._create_pdf_base("Student Attendance Report", "All Time")
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, _pdf_text("Summary", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "", 10)
        for label, val in [
            ("Total Classes", data.get("total_classes", 0)),
            ("Present", data.get("present_count", 0)),
            ("Absent", data.get("absent_count", 0)),
            ("Percentage", f"{data.get('attendance_percentage', 0.0)}%"),
        ]:
            pdf.cell(0, 6, _pdf_text(f"{label}: {val}", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

        pdf.set_font(font, "B", 10)
        pdf.cell(60, 8, _pdf_text("Date", uni), border=1)
        pdf.cell(60, 8, _pdf_text("Status", uni), border=1)
        pdf.cell(60, 8, _pdf_text("Session ID", uni), border=1, new_x="LMARGIN", new_y="NEXT")

        pdf.set_font(font, "", 10)
        for record in data.get("history", []):
            pdf.cell(60, 8, _pdf_text(record.get("date"), uni), border=1)
            pdf.cell(60, 8, _pdf_text(str(record.get("status")).capitalize(), uni), border=1)
            pdf.cell(60, 8, _pdf_text(record.get("session_id"), uni), border=1, new_x="LMARGIN", new_y="NEXT")

        return bytes(pdf.output())

    # --- Teacher Reports ---
    def generate_teacher_csv(self, data: Dict[str, Any], period_str: str) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(_safe_row(["Class Attendance Report"]))
        writer.writerow(_safe_row(["Period", period_str]))
        writer.writerow(_safe_row(["Total Sessions", data.get("total_sessions", 0)]))
        writer.writerow(_safe_row(["Total Records", data.get("total_records", 0)]))
        writer.writerow(_safe_row(["Present", data.get("present_count", 0)]))
        writer.writerow(_safe_row(["Absent", data.get("absent_count", 0)]))
        writer.writerow(_safe_row(["Overall Percentage", f"{data.get('attendance_percentage', 0.0)}%"]))
        writer.writerow([])
        writer.writerow(_safe_row(["USN", "Name", "Total Classes", "Present", "Absent", "Percentage"]))
        for student in data.get("student_stats", []):
            writer.writerow(_safe_row([
                student.get("usn"),
                student.get("name"),
                student.get("total_classes"),
                student.get("present_count"),
                student.get("absent_count"),
                f"{student.get('attendance_percentage')}%",
            ]))
        return output.getvalue()

    def generate_teacher_pdf(self, data: Dict[str, Any], period_str: str) -> bytes:
        pdf, font, uni = self._create_pdf_base("Class Attendance Report", period_str)
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, _pdf_text("Summary", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "", 10)
        pdf.cell(60, 6, _pdf_text(f"Total Sessions: {data.get('total_sessions', 0)}", uni))
        pdf.cell(60, 6, _pdf_text(f"Total Records: {data.get('total_records', 0)}", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(60, 6, _pdf_text(f"Present: {data.get('present_count', 0)}", uni))
        pdf.cell(60, 6, _pdf_text(f"Absent: {data.get('absent_count', 0)}", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 6, _pdf_text(f"Overall Percentage: {data.get('attendance_percentage', 0.0)}%", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

        pdf.set_font(font, "B", 10)
        pdf.cell(35, 8, _pdf_text("USN", uni), border=1)
        pdf.cell(65, 8, _pdf_text("Name", uni), border=1)
        pdf.cell(20, 8, _pdf_text("Total", uni), border=1, align="C")
        pdf.cell(22, 8, _pdf_text("Present", uni), border=1, align="C")
        pdf.cell(22, 8, _pdf_text("Absent", uni), border=1, align="C")
        pdf.cell(22, 8, _pdf_text("Rate %", uni), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font(font, "", 10)
        for student in data.get("student_stats", []):
            pdf.cell(35, 8, _pdf_text(student.get("usn"), uni), border=1)
            pdf.cell(65, 8, _pdf_text(str(student.get("name"))[:28], uni), border=1)
            pdf.cell(20, 8, _pdf_text(student.get("total_classes"), uni), border=1, align="C")
            pdf.cell(22, 8, _pdf_text(student.get("present_count"), uni), border=1, align="C")
            pdf.cell(22, 8, _pdf_text(student.get("absent_count"), uni), border=1, align="C")
            pdf.cell(22, 8, _pdf_text(f"{student.get('attendance_percentage')}%", uni), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

        return bytes(pdf.output())

    # --- HOD Reports ---
    def generate_hod_csv(self, data: Dict[str, Any], period_str: str) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(_safe_row(["Department Attendance Report"]))
        writer.writerow(_safe_row(["Period", period_str]))
        writer.writerow(_safe_row(["Total Sessions", data.get("total_sessions", 0)]))
        writer.writerow(_safe_row(["Overall Percentage", f"{data.get('attendance_percentage', 0.0)}%"]))
        writer.writerow([])
        writer.writerow(_safe_row(["Section Breakdown"]))
        writer.writerow(_safe_row(["Semester", "Section", "Total Classes", "Present", "Absent", "Percentage"]))
        for sec in data.get("section_stats", []):
            writer.writerow(_safe_row([
                sec.get("semester"),
                sec.get("section"),
                sec.get("total_classes"),
                sec.get("present_count"),
                sec.get("absent_count"),
                f"{sec.get('attendance_percentage')}%",
            ]))
        writer.writerow([])
        writer.writerow(_safe_row(["Student Breakdown"]))
        writer.writerow(_safe_row(["USN", "Name", "Total Classes", "Present", "Absent", "Percentage"]))
        for student in data.get("student_stats", []):
            writer.writerow(_safe_row([
                student.get("usn"),
                student.get("name"),
                student.get("total_classes"),
                student.get("present_count"),
                student.get("absent_count"),
                f"{student.get('attendance_percentage')}%",
            ]))
        return output.getvalue()

    def generate_hod_pdf(self, data: Dict[str, Any], period_str: str) -> bytes:
        pdf, font, uni = self._create_pdf_base("Department Attendance Report", period_str)
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, _pdf_text("Summary", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "", 10)
        pdf.cell(60, 6, _pdf_text(f"Total Sessions: {data.get('total_sessions', 0)}", uni))
        pdf.cell(60, 6, _pdf_text(f"Overall Percentage: {data.get('attendance_percentage', 0.0)}%", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, _pdf_text("Section Breakdown", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "B", 10)
        for label, width in [("Semester", 30), ("Section", 30), ("Total", 30), ("Present", 30), ("Absent", 30), ("Rate %", 30)]:
            pdf.cell(width, 8, _pdf_text(label, uni), border=1, align="C" if width == 30 and label != "Semester" else "L")
        pdf.ln()

        pdf.set_font(font, "", 10)
        for sec in data.get("section_stats", []):
            pdf.cell(30, 8, _pdf_text(sec.get("semester"), uni), border=1)
            pdf.cell(30, 8, _pdf_text(sec.get("section"), uni), border=1, align="C")
            pdf.cell(30, 8, _pdf_text(sec.get("total_classes"), uni), border=1, align="C")
            pdf.cell(30, 8, _pdf_text(sec.get("present_count"), uni), border=1, align="C")
            pdf.cell(30, 8, _pdf_text(sec.get("absent_count"), uni), border=1, align="C")
            pdf.cell(30, 8, _pdf_text(f"{sec.get('attendance_percentage')}%", uni), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

        return bytes(pdf.output())

    # --- Admin Reports ---
    def generate_admin_csv(self, data: Dict[str, Any], period_str: str) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(_safe_row(["System Attendance Report"]))
        writer.writerow(_safe_row(["Period", period_str]))
        writer.writerow(_safe_row(["Total Active Departments", data.get("total_departments_active", 0)]))
        writer.writerow(_safe_row(["Total Sessions", data.get("total_sessions", 0)]))
        writer.writerow(_safe_row(["Overall Percentage", f"{data.get('attendance_percentage', 0.0)}%"]))
        writer.writerow([])
        writer.writerow(_safe_row(["Department Breakdown"]))
        writer.writerow(_safe_row(["Department ID", "Department Name", "Total Sessions", "Present", "Absent", "Percentage"]))
        for dept in data.get("department_stats", []):
            writer.writerow(_safe_row([
                dept.get("department_id"),
                dept.get("department_name"),
                dept.get("total_sessions"),
                dept.get("present_count"),
                dept.get("absent_count"),
                f"{dept.get('attendance_percentage')}%",
            ]))
        return output.getvalue()

    def generate_admin_pdf(self, data: Dict[str, Any], period_str: str) -> bytes:
        pdf, font, uni = self._create_pdf_base("System Attendance Report", period_str)
        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, _pdf_text("Summary", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "", 10)
        pdf.cell(60, 6, _pdf_text(f"Active Departments: {data.get('total_departments_active', 0)}", uni))
        pdf.cell(60, 6, _pdf_text(f"Total Sessions: {data.get('total_sessions', 0)}", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 6, _pdf_text(f"Overall Percentage: {data.get('attendance_percentage', 0.0)}%", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

        pdf.set_font(font, "B", 12)
        pdf.cell(0, 8, _pdf_text("Department Breakdown", uni), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(font, "B", 10)
        pdf.cell(20, 8, _pdf_text("ID", uni), border=1)
        pdf.cell(70, 8, _pdf_text("Department Name", uni), border=1)
        pdf.cell(25, 8, _pdf_text("Sessions", uni), border=1, align="C")
        pdf.cell(25, 8, _pdf_text("Present", uni), border=1, align="C")
        pdf.cell(25, 8, _pdf_text("Absent", uni), border=1, align="C")
        pdf.cell(25, 8, _pdf_text("Rate %", uni), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font(font, "", 10)
        for dept in data.get("department_stats", []):
            pdf.cell(20, 8, _pdf_text(dept.get("department_id"), uni), border=1)
            pdf.cell(70, 8, _pdf_text(str(dept.get("department_name"))[:32], uni), border=1)
            pdf.cell(25, 8, _pdf_text(dept.get("total_sessions"), uni), border=1, align="C")
            pdf.cell(25, 8, _pdf_text(dept.get("present_count"), uni), border=1, align="C")
            pdf.cell(25, 8, _pdf_text(dept.get("absent_count"), uni), border=1, align="C")
            pdf.cell(25, 8, _pdf_text(f"{dept.get('attendance_percentage')}%", uni), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

        return bytes(pdf.output())


report_service = ReportService()
