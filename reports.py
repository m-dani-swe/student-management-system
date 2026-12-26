"""Report card, attendance report, year-end promotion, CSV export and backup."""

import csv
import io
import os
import re
import sqlite3
import tempfile
from datetime import date

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, send_file, url_for

from access import require, student_in_scope, students_in_scope
from db import get_db, one, run
from modules import class_groups
from records import attendance_stats, load
from sections import CLASSES, class_order, next_class
from students import get_grade, get_student, roll_key

reports_bp = Blueprint("reports", __name__)


def filter_students(args):
    """The students a user may see, filtered and sorted by the URL options."""
    students = students_in_scope()
    query = args.get("q", "").strip()
    if query:
        students = [s for s in students if query == str(s["id"]) or query.lower() in s["name"].lower()
                    or query == str(s.get("roll") or "")]
    if args.get("class_name"):
        students = [s for s in students if s.get("class_name") == args["class_name"]]
    if args.get("section"):
        students = [s for s in students if s.get("section") == args["section"]]
    if args.get("sort") == "marks":
        return sorted(students, key=lambda s: s["marks"], reverse=True)
    return sorted(students, key=lambda s: (class_order(s.get("class_name")), s.get("section") or "",
                                           roll_key(s)))


def safe_cell(value):
    """Stop spreadsheet programs from running text that starts with = + - @ as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text and text[0] in "=+-@\t\r" else text


def csv_response(filename, header, table):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    for row in table:
        writer.writerow([safe_cell(c) for c in row])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@reports_bp.route("/students/export.csv")
@require("admin", "teacher")
def export_students():
    students = filter_students(request.args)
    return csv_response("students.csv",
                        ["ID", "Name", "Class", "Section", "Roll", "Gender", "Date of birth",
                         "E-mail", "Phone", "Marks", "Grade"],
                        [[s["id"], s["name"], s["class_name"], s["section"], s["roll"], s["gender"],
                          s["dob"], s["email"], s["phone"], s["marks"], get_grade(s["marks"])]
                         for s in students])


# ---------- Report card ----------

@reports_bp.route("/students/<int:student_id>/report")
def report_card(student_id):
    student = get_student(student_id)
    if not student or not student_in_scope(student):
        abort(403)

    exams = {}
    for r in load("results"):
        if r["student"] != str(student_id):
            continue
        obtained, total = float(r["obtained"]), float(r["total"])
        percent = obtained * 100 / total if total else 0
        exams.setdefault(r["exam"], []).append(
            {"subject": r["subject"], "obtained": obtained, "total": total,
             "percent": round(percent, 1), "grade": get_grade(percent), "remarks": r["remarks"]})
    summary = []
    for name, subjects in exams.items():
        got, out_of = sum(x["obtained"] for x in subjects), sum(x["total"] for x in subjects)
        percent = got * 100 / out_of if out_of else 0
        summary.append({"exam": name, "subjects": subjects, "obtained": got, "total": out_of,
                        "percent": round(percent, 1), "grade": get_grade(percent)})

    attendance = attendance_stats([r for r in load("attendance") if r["student"] == str(student_id)])
    return render_template("report_card.html", student=student, summary=summary,
                           attendance=attendance, today=date.today().strftime("%d %B %Y"))


# ---------- Attendance report ----------

@reports_bp.route("/attendance-report")
@require("admin", "teacher")
def attendance_report():
    month = request.args.get("month", "")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        month = date.today().strftime("%Y-%m")
    class_name, section = request.args.get("class_name", ""), request.args.get("section", "")
    groups = class_groups()
    chosen = (class_name, section) in groups

    table, days = [], 0
    if chosen:
        students = sorted([s for s in students_in_scope()
                           if s.get("class_name") == class_name and s.get("section") == section],
                          key=roll_key)
        records = [r for r in load("attendance") if r["date"].startswith(month)]
        days = len({r["date"] for r in records if r["student"] in {str(s["id"]) for s in students}})
        for s in students:
            stats = attendance_stats([r for r in records if r["student"] == str(s["id"])])
            table.append({"student": s, **stats, "low": stats["percent"] is not None and stats["percent"] < 75})

    if chosen and request.args.get("format") == "csv":
        return csv_response(f"attendance-{class_name}-{section}-{month}.csv",
                            ["Roll", "Name", "Present", "Absent", "Late", "Leave", "Days marked", "Attendance %"],
                            [[t["student"]["roll"], t["student"]["name"], t["Present"], t["Absent"],
                              t["Late"], t["Leave"], t["days"], "" if t["percent"] is None else t["percent"]]
                             for t in table])
    return render_template("attendance_report.html", groups=groups, chosen=chosen, table=table,
                           month=month, days=days, class_name=class_name, section=section)


# ---------- Year-end promotion ----------

@reports_bp.route("/promote", methods=["GET", "POST"])
@require("admin")
def promote():
    counts = {r["class_name"]: r["n"] for r in get_db().execute(
        "SELECT class_name, COUNT(*) AS n FROM students GROUP BY class_name").fetchall()}
    plan = [(c, next_class(c), counts.get(c, 0)) for c in CLASSES]

    if request.method == "POST":
        if request.form.get("confirm", "").strip().upper() != "PROMOTE":
            flash('Type PROMOTE in the box to confirm.', "error")
        else:
            cases = " ".join("WHEN ? THEN ?" for _ in CLASSES)
            args = [x for c in CLASSES for x in (c, next_class(c))]
            run(f"UPDATE students SET class_name = CASE class_name {cases} ELSE class_name END "
                f"WHERE class_name IN ({','.join('?' for _ in CLASSES)})", args + CLASSES)
            run("INSERT OR REPLACE INTO meta VALUES ('last_promotion', ?)", (date.today().isoformat(),))
            flash("Everyone has moved up one class. 10th grade students are now Alumni.", "success")
            return redirect(url_for("student_list"))

    last = one("SELECT value FROM meta WHERE key='last_promotion'")
    return render_template("promote.html", plan=plan, last=last["value"] if last else None,
                           total=sum(n for _, _, n in plan))


# ---------- Backup ----------

@reports_bp.route("/backup", methods=["POST"])
@require("admin")
def backup():
    """Download a copy of the whole database."""
    handle, path = tempfile.mkstemp(suffix=".db")
    os.close(handle)
    try:
        target = sqlite3.connect(path)
        get_db().backup(target)
        target.close()
        with open(path, "rb") as file:
            data = io.BytesIO(file.read())
    finally:
        os.remove(path)
    return send_file(data, as_attachment=True, mimetype="application/octet-stream",
                     download_name=f"school-backup-{date.today().isoformat()}.db")
