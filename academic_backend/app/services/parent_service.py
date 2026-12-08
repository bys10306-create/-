import html
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.course import Course, Enrollment, Lesson, LessonProgress
from app.models.user import ParentStudentLink, User


class ParentService:
    def __init__(self, db: Session):
        self.db = db

    def create_request(self, parent_id: int, student_id: int, relationship: str) -> ParentStudentLink:
        if parent_id == student_id:
            raise HTTPException(status_code=400, detail="A parent cannot link to their own account")

        student = self.db.query(User).filter(User.id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        existing = self.db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.student_id == student_id,
        ).first()
        if existing:
            if existing.status == "rejected":
                existing.status = "pending"
                existing.relationship = relationship.strip() or "guardian"
                self.db.commit()
                self.db.refresh(existing)
                return existing
            return existing

        link = ParentStudentLink(
            parent_id=parent_id,
            student_id=student_id,
            relationship=relationship.strip() or "guardian",
            status="pending",
        )
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        return link

    def get_link(self, link_id: int) -> ParentStudentLink:
        link = self.db.query(ParentStudentLink).filter(ParentStudentLink.id == link_id).first()
        if not link:
            raise HTTPException(status_code=404, detail="Parent link not found")
        return link

    def accept_request(self, link_id: int, student_id: int) -> ParentStudentLink:
        link = self.get_link(link_id)
        if link.student_id != student_id:
            raise HTTPException(status_code=403, detail="Only the student can accept this request")
        link.status = "active"
        link.accepted_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(link)
        return link

    def reject_request(self, link_id: int, student_id: int) -> ParentStudentLink:
        link = self.get_link(link_id)
        if link.student_id != student_id:
            raise HTTPException(status_code=403, detail="Only the student can reject this request")
        link.status = "rejected"
        self.db.commit()
        self.db.refresh(link)
        return link

    def list_children(self, parent_id: int) -> List[ParentStudentLink]:
        return self.db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.status == "active",
        ).order_by(ParentStudentLink.created_at.desc()).all()

    def list_requests(self, student_id: int) -> List[ParentStudentLink]:
        return self.db.query(ParentStudentLink).filter(
            ParentStudentLink.student_id == student_id,
        ).order_by(ParentStudentLink.created_at.desc()).all()

    # ---- Reports ----
    def get_active_link(self, parent_id: int, student_id: int) -> ParentStudentLink:
        link = self.db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.student_id == student_id,
            ParentStudentLink.status == "active",
        ).first()
        if not link:
            raise HTTPException(
                status_code=403,
                detail="No active link between this parent and the requested student",
            )
        return link

    def _course_progress_rows(self, student_id: int) -> List[dict]:
        """Progress of a student in every course he/she is enrolled in."""
        enrollments = self.db.query(Enrollment).filter(
            Enrollment.student_id == student_id,
        ).order_by(Enrollment.last_activity_at.desc()).all()

        rows: List[dict] = []
        for enrollment in enrollments:
            course = enrollment.course
            if not course:
                continue

            lesson_ids = [
                row[0]
                for row in self.db.query(Lesson.id).filter(Lesson.course_id == course.id).all()
            ]
            total_lessons = len(lesson_ids)
            completed_lessons = 0
            if lesson_ids:
                completed_lessons = self.db.query(LessonProgress).filter(
                    LessonProgress.enrollment_id == enrollment.id,
                    LessonProgress.lesson_id.in_(lesson_ids),
                    LessonProgress.completed.is_(True),
                ).count()
            watch_time = self.db.query(
                func.coalesce(func.sum(LessonProgress.watch_time_seconds), 0)
            ).filter(
                LessonProgress.enrollment_id == enrollment.id,
            ).scalar() or 0

            instructor = course.instructor
            instructor_name = None
            if instructor:
                instructor_name = instructor.full_name or instructor.username

            rows.append({
                "course_id": course.id,
                "course_title": course.title,
                "category": course.category,
                "level": course.level,
                "instructor_name": instructor_name,
                "status": enrollment.status,
                "progress_percent": enrollment.progress_percent or 0,
                "completed_lessons": completed_lessons,
                "total_lessons": total_lessons,
                "total_watch_time_seconds": int(watch_time),
                "enrolled_at": enrollment.enrolled_at,
                "last_activity_at": enrollment.last_activity_at,
            })
        return rows

    @staticmethod
    def _aggregate(rows: List[dict]) -> dict:
        total_courses = len(rows)
        completed_courses = sum(1 for row in rows if row["status"] == "completed")
        average_progress = (
            round(sum(row["progress_percent"] for row in rows) / total_courses)
            if total_courses
            else 0
        )
        watch_time = sum(row["total_watch_time_seconds"] for row in rows)
        completed_lessons = sum(row["completed_lessons"] for row in rows)
        total_lessons = sum(row["total_lessons"] for row in rows)
        activity_dates = [row["last_activity_at"] for row in rows if row["last_activity_at"]]
        last_activity_at = max(activity_dates) if activity_dates else None
        return {
            "total_courses": total_courses,
            "completed_courses": completed_courses,
            "average_progress": average_progress,
            "total_watch_time_seconds": watch_time,
            "total_completed_lessons": completed_lessons,
            "total_lessons": total_lessons,
            "last_activity_at": last_activity_at,
        }

    def get_child_report(self, parent_id: int, student_id: int) -> dict:
        """Build a full progress report for a child linked to this parent."""
        link = self.get_active_link(parent_id, student_id)
        student = self.db.query(User).filter(User.id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        rows = self._course_progress_rows(student_id)
        summary = self._aggregate(rows)
        return {
            "student": student,
            "link_id": link.id,
            "relationship": link.relationship,
            "linked_at": link.created_at,
            "generated_at": datetime.now(timezone.utc),
            "courses": rows,
            **summary,
        }

    def get_child_overview(self, link: ParentStudentLink) -> dict:
        rows = self._course_progress_rows(link.student_id)
        summary = self._aggregate(rows)
        return {
            "link_id": link.id,
            "relationship": link.relationship,
            "student": link.student,
            **summary,
        }

    def get_overview(self, parent_id: int) -> dict:
        parent = self.db.query(User).filter(User.id == parent_id).first()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent not found")

        children = [self.get_child_overview(link) for link in self.list_children(parent_id)]
        total_courses = sum(child["total_courses"] for child in children)
        average_progress = (
            round(sum(child["average_progress"] for child in children) / len(children))
            if children
            else 0
        )
        activity_dates = [
            child["last_activity_at"] for child in children if child["last_activity_at"]
        ]
        return {
            "parent": parent,
            "children_count": len(children),
            "total_courses": total_courses,
            "completed_courses": sum(child["completed_courses"] for child in children),
            "average_progress": average_progress,
            "total_watch_time_seconds": sum(
                child["total_watch_time_seconds"] for child in children
            ),
            "last_activity_at": max(activity_dates) if activity_dates else None,
            "generated_at": datetime.now(timezone.utc),
            "children": children,
        }

    # ---- Exports ----
    @staticmethod
    def _format_datetime(value: Optional[datetime]) -> str:
        if not value:
            return ""
        return value.strftime("%Y-%m-%d %H:%M")

    def build_csv(self, report: dict) -> str:
        """Excel-friendly CSV export (UTF-8 BOM) of a child report."""
        student = report["student"]
        lines = [
            "تقرير تقدم الطالب",
            f"اسم الطالب,{student.full_name or student.username}",
            f"اسم المستخدم,{student.username}",
            f"صلة القرابة,{report['relationship']}",
            f"تاريخ الربط,{self._format_datetime(report['linked_at'])}",
            f"تاريخ إصدار التقرير,{self._format_datetime(report['generated_at'])}",
            f"عدد الدورات,{report['total_courses']}",
            f"الدورات المكتملة,{report['completed_courses']}",
            f"متوسط التقدم,{report['average_progress']}%",
            f"دقائق المشاهدة,{round(report['total_watch_time_seconds'] / 60)}",
            "",
            "الدورة,المادة,المستوى,المعلم,الحالة,نسبة التقدم,دروس مكتملة,إجمالي الدروس,دقائق المشاهدة,آخر نشاط",
        ]
        for row in report["courses"]:
            lines.append(",".join([
                f"\"{row['course_title']}\"",
                f"\"{row['category'] or ''}\"",
                f"\"{row['level'] or ''}\"",
                f"\"{row['instructor_name'] or ''}\"",
                f"\"{row['status']}\"",
                str(row["progress_percent"]),
                str(row["completed_lessons"]),
                str(row["total_lessons"]),
                str(round(row["total_watch_time_seconds"] / 60)),
                self._format_datetime(row["last_activity_at"]),
            ]))
        return "\ufeff" + "\n".join(lines)

    def build_printable_html(self, report: dict) -> str:
        """A self-contained RTL page that prints/saves as PDF from the browser."""
        student = report["student"]
        student_name = html.escape(student.full_name or student.username)

        def minutes(seconds: int) -> str:
            return f"{round(seconds / 60)}"

        rows_html = "".join(
            "<tr>"
            f"<td>{row['order_hint']}</td>"
            f"<td>{html.escape(row['course_title'])}</td>"
            f"<td>{html.escape(row['category'] or '-')}</td>"
            f"<td>{html.escape(row['instructor_name'] or '-')}</td>"
            f"<td>{'مكتمل' if row['status'] == 'completed' else 'نشط'}</td>"
            f"<td>{row['progress_percent']}%</td>"
            f"<td>{row['completed_lessons']} / {row['total_lessons']}</td>"
            f"<td>{minutes(row['total_watch_time_seconds'])}</td>"
            f"<td>{self._format_datetime(row['last_activity_at']) or '-'}</td>"
            "</tr>"
            for row in [
                {**row, "order_hint": index}
                for index, row in enumerate(report["courses"], start=1)
            ]
        )

        if not rows_html:
            rows_html = '<tr><td colspan="9">لا يوجد تسجيل في أي دورة بعد</td></tr>'

        return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<title>تقرير تقدم الطالب - {student_name}</title>
<style>
  @page {{ size: A4; margin: 14mm; }}
  body {{ font-family: "Segoe UI", Tahoma, Arial, sans-serif; color: #111827; margin: 0; padding: 24px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  h2 {{ font-size: 15px; margin: 24px 0 8px; color: #374151; }}
  .muted {{ color: #6b7280; font-size: 12px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }}
  .card {{ border: 1px solid #e5e7eb; border-radius: 10px; padding: 10px 14px; min-width: 120px; }}
  .card .value {{ font-size: 20px; font-weight: 700; color: #1d4ed8; }}
  .card .label {{ font-size: 11px; color: #6b7280; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 12px; }}
  th, td {{ border: 1px solid #e5e7eb; padding: 6px 8px; text-align: right; }}
  th {{ background: #f3f4f6; font-weight: 600; }}
  .toolbar {{ margin-bottom: 12px; }}
  .toolbar button {{ background: #1d4ed8; color: #fff; border: 0; border-radius: 8px; padding: 8px 16px; cursor: pointer; font-size: 14px; }}
  .footer {{ margin-top: 22px; font-size: 11px; color: #9ca3af; }}
  @media print {{ .toolbar {{ display: none; }} body {{ padding: 0; }} }}
</style>
</head>
<body>
<div class="toolbar">
  <button type="button" onclick="window.print()">طباعة / حفظ PDF</button>
</div>

<h1>تقرير تقدم الطالب</h1>
<div class="muted">
  الطالب: {student_name} ({html.escape(student.username)}) &nbsp;|&nbsp;
  صلة القرابة: {html.escape(report['relationship'])} &nbsp;|&nbsp;
  تاريخ إصدار التقرير: {self._format_datetime(report['generated_at'])}
</div>

<div class="cards">
  <div class="card"><div class="value">{report['total_courses']}</div><div class="label">عدد الدورات</div></div>
  <div class="card"><div class="value">{report['completed_courses']}</div><div class="label">دورات مكتملة</div></div>
  <div class="card"><div class="value">{report['average_progress']}%</div><div class="label">متوسط التقدم</div></div>
  <div class="card"><div class="value">{report['total_completed_lessons']} / {report['total_lessons']}</div><div class="label">دروس مكتملة</div></div>
  <div class="card"><div class="value">{minutes(report['total_watch_time_seconds'])}</div><div class="label">دقيقة مشاهدة</div></div>
</div>

<h2>تفاصيل الدورات</h2>
<table>
  <thead>
    <tr>
      <th>#</th>
      <th>الدورة</th>
      <th>المادة</th>
      <th>المعلم</th>
      <th>الحالة</th>
      <th>التقدم</th>
      <th>دروس</th>
      <th>دقائق المشاهدة</th>
      <th>آخر نشاط</th>
    </tr>
  </thead>
  <tbody>{rows_html}</tbody>
</table>

<div class="footer">تم إنشاء هذا التقرير آلياً من منصة الملازم الذكية.</div>
</body>
</html>"""
