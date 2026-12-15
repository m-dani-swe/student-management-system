"""Web routes shared by all the sections."""

from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from access import page_access, record_visible, require, role, students_in_scope, teacher_classes
from records import add_id, check, load, people, save
from sections import CLASSES, PAGES, SECTIONS
from students import load_students

modules_bp = Blueprint("modules", __name__)


def get_page(page, need="r"):
    """The page's title and fields. Blocks anyone without the needed right (r, w or d)."""
    if page not in PAGES:
        abort(404)
    if need not in page_access(page):
        abort(403)
    return PAGES[page]


def display(field, value, names):
    """Turn a stored value into text for the table."""
    if not value:
        return "-"
    if field["type"] in ("student", "teacher"):
        return names[field["type"]].get(value, f"Removed (ID {value})")
    return value


@modules_bp.route("/s/<page>/")
def listing(page):
    title, fields = get_page(page, "r")
    access = page_access(page)
    records = [r for r in load(page) if record_visible(page, r)]
    names = people()
    search = request.args.get("search", "").strip().lower()

    rows = [(r["id"], [display(f, r.get(f["name"], ""), names) for f in fields]) for r in records]
    if search:
        rows = [row for row in rows if search in " ".join(row[1]).lower()]

    summary = []
    if page == "account":
        paid = [r for r in records if r["status"] == "Paid"]
        income = sum(float(r["amount"]) for r in paid if r["kind"] == "Income")
        expense = sum(float(r["amount"]) for r in paid if r["kind"] == "Expense")
        summary = [("Income (paid)", f"{income:,.2f}"), ("Expense (paid)", f"{expense:,.2f}"),
                   ("Balance", f"{income - expense:,.2f}")]
    if page == "attendance":
        today = [r for r in records if r["date"] == date.today().isoformat()]
        summary = [(f"{status} today", sum(r["status"] == status for r in today))
                   for status in ("Present", "Absent", "Late", "Leave")]

    return render_template("list.html", page=page, title=title, fields=fields, rows=rows,
                           search=search, summary=summary,
                           can_add="w" in access, can_edit="w" in access, can_delete="d" in access)


@modules_bp.route("/s/<page>/add", methods=["GET", "POST"])
@modules_bp.route("/s/<page>/<int:record_id>/edit", methods=["GET", "POST"])
def form(page, record_id=None):
    title, fields = get_page(page, "w")
    records = load(page)
    record = None
    if record_id is not None:
        record = next((r for r in records if r["id"] == record_id), None)
        if not record or not record_visible(page, record):
            abort(404)

    names = people()
    if role() != "admin":  # teachers can only pick students they teach
        names["student"] = {str(s["id"]): s["name"] for s in students_in_scope()}
        names["teacher"] = {}

    values = dict(record or {})
    if request.method == "POST":
        values = {f["name"]: request.form.get(f["name"], "").strip() for f in fields}
        error = check(page, fields, values, [r for r in records if r is not record])
        if not error:
            for f in fields:
                if f["type"] in ("student", "teacher") and values[f["name"]] \
                        and values[f["name"]] not in names[f["type"]]:
                    error = f"{f['label']}: you cannot choose that person."
        if error:
            flash(error, "error")
        else:
            if record:
                values["id"] = record["id"]
                records[records.index(record)] = values
            else:
                add_id(page, records, values)
            save(page, records)
            flash("Saved successfully.", "success")
            return redirect(url_for("modules.listing", page=page))

    return render_template("record_form.html", page=page, title=title, fields=fields,
                           values=values, names=names, editing=record is not None)


@modules_bp.route("/s/<page>/<int:record_id>/delete", methods=["POST"])
def delete(page, record_id):
    get_page(page, "d")
    records = load(page)
    record = next((r for r in records if r["id"] == record_id), None)
    if record and record_visible(page, record):
        save(page, [r for r in records if r["id"] != record_id])
        flash("Deleted successfully.", "success")
    else:
        flash("Record not found.", "error")
    return redirect(url_for("modules.listing", page=page))


@modules_bp.route("/class-attendance", methods=["GET", "POST"])
@require("admin", "teacher")
def class_attendance():
    """Mark a whole class at once. Teachers only see the students they teach."""
    values = request.values
    class_name = values.get("class_name", "")
    section = values.get("section", "")
    day = values.get("date") or date.today().isoformat()
    pool = load_students() if role() == "admin" else students_in_scope()
    students = [s for s in pool if s.get("class_name") == class_name and s.get("section") == section]
    records = load("attendance")
    marked = {r["student"]: r for r in records if r["date"] == day}

    if request.method == "POST":
        for student in students:
            key = str(student["id"])
            status = request.form.get("status_" + key)
            if status not in ("Present", "Absent", "Late", "Leave"):
                continue
            if key in marked:
                marked[key]["status"] = status
            else:
                add_id("attendance", records, {"student": key, "date": day, "status": status, "remarks": ""})
        save("attendance", records)
        flash("Class attendance saved.", "success")
        return redirect(url_for("modules.listing", page="attendance"))

    classes = CLASSES if role() == "admin" else sorted(teacher_classes() | {s["class_name"] for s in pool if s.get("class_name")})
    return render_template("class_attendance.html", students=students, marked=marked, day=day,
                           class_name=class_name, section=section,
                           classes=classes, sections=SECTIONS)
