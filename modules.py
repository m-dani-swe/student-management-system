"""Web routes shared by all the sections."""

from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from access import page_access, record_visible, require, role, students_in_scope, teacher_scope
from records import (add_record, change_record, check, delete_record, get_record, load,
                     mark_attendance, people)
from sections import PAGES, class_order
from students import roll_key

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
    record = None
    if record_id is not None:
        record = get_record(page, record_id)
        if not record or not record_visible(page, record):
            abort(404)

    names = people()
    if role() != "admin":  # teachers can only pick students they teach
        names["student"] = {str(s["id"]): s["name"] for s in students_in_scope()}
        names["teacher"] = {}

    values = dict(record or {})
    if request.method == "POST":
        values = {f["name"]: request.form.get(f["name"], "").strip() for f in fields}
        others = [r for r in load(page) if r["id"] != record_id]
        error = check(page, fields, values, others)
        if not error:
            for f in fields:
                if f["type"] in ("student", "teacher") and values[f["name"]] \
                        and values[f["name"]] not in names[f["type"]]:
                    error = f"{f['label']}: you cannot choose that person."
        if error:
            flash(error, "error")
        else:
            if record:
                change_record(page, record["id"], values)
            else:
                add_record(page, values)
            flash("Saved successfully.", "success")
            return redirect(url_for("modules.listing", page=page))

    return render_template("record_form.html", page=page, title=title, fields=fields,
                           values=values, names=names, editing=record is not None)


@modules_bp.route("/s/<page>/<int:record_id>/delete", methods=["POST"])
def delete(page, record_id):
    get_page(page, "d")
    record = get_record(page, record_id)
    if record and record_visible(page, record):
        delete_record(page, record_id)
        flash("Deleted successfully.", "success")
    else:
        flash("Record not found.", "error")
    return redirect(url_for("modules.listing", page=page))


def class_groups():
    """(class, section) pairs the current user may take attendance for, in KG..10 order."""
    groups = {(s["class_name"], s["section"]) for s in students_in_scope() if s.get("class_name")}
    if role() == "teacher":
        groups |= set(teacher_scope()[0])
    return sorted(groups, key=lambda pair: (class_order(pair[0]), pair[1]))


def attendance_overview(day):
    """For each class: how many students, and how many are already marked on this date."""
    status = {r["student"]: r["status"] for r in load("attendance") if r["date"] == day}
    pool = students_in_scope()
    overview = []
    for class_name, section in class_groups():
        members = [str(s["id"]) for s in pool
                   if s.get("class_name") == class_name and s.get("section") == section]
        marked = [status[m] for m in members if m in status]
        overview.append({"class_name": class_name, "section": section, "total": len(members),
                         "marked": len(marked), "present": marked.count("Present"),
                         "absent": marked.count("Absent"),
                         "done": bool(members) and len(marked) == len(members)})
    return overview


@modules_bp.route("/class-attendance", methods=["GET", "POST"])
@require("admin", "teacher")
def class_attendance():
    """Take attendance for a whole class on one page."""
    today = date.today().isoformat()
    class_name = request.values.get("class_name", "")
    section = request.values.get("section", "")
    day = request.values.get("date") or today
    try:
        date.fromisoformat(day)
    except ValueError:
        day = today

    chosen = (class_name, section) in class_groups()
    students = sorted([s for s in students_in_scope()
                       if s.get("class_name") == class_name and s.get("section") == section],
                      key=roll_key) if chosen else []
    saved = {r["student"]: r["status"] for r in load("attendance") if r["date"] == day}

    if request.method == "POST":
        if not chosen:
            flash("Choose one of your classes first.", "error")
        elif day > today:
            flash("You cannot take attendance for a future date.", "error")
        else:
            statuses = {}
            for student in students:
                status = request.form.get("status_" + str(student["id"]))
                if status in ("Present", "Absent", "Late", "Leave"):
                    statuses[str(student["id"])] = status
            mark_attendance(day, statuses)
            counts = {k: list(statuses.values()).count(k) for k in ("Present", "Absent", "Late", "Leave")}
            flash(f"Attendance saved for {class_name}-{section} on {day}: {counts['Present']} present, "
                  f"{counts['Absent']} absent, {counts['Late']} late, {counts['Leave']} on leave.", "success")
            return redirect(url_for("modules.class_attendance", class_name=class_name,
                                    section=section, date=day))
        saved = {r["student"]: r["status"] for r in load("attendance") if r["date"] == day}

    return render_template("class_attendance.html", students=students, saved=saved, day=day,
                           today=today, class_name=class_name, section=section, chosen=chosen,
                           overview=attendance_overview(day),
                           already=any(str(s["id"]) in saved for s in students))
