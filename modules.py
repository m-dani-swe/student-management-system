"""Web routes shared by all the sections."""

from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from records import add_id, check, load, people, save
from sections import CLASSES, PAGES, SECTIONS
from students import load_students

modules_bp = Blueprint("modules", __name__)


def get_page(page):
    if page not in PAGES:
        abort(404)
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
    title, fields = get_page(page)
    records = load(page)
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
                           search=search, summary=summary)


@modules_bp.route("/s/<page>/add", methods=["GET", "POST"])
@modules_bp.route("/s/<page>/<int:record_id>/edit", methods=["GET", "POST"])
def form(page, record_id=None):
    title, fields = get_page(page)
    records = load(page)
    record = None
    if record_id is not None:
        record = next((r for r in records if r["id"] == record_id), None)
        if not record:
            abort(404)

    values = dict(record or {})
    if request.method == "POST":
        values = {f["name"]: request.form.get(f["name"], "").strip() for f in fields}
        error = check(page, fields, values, [r for r in records if r is not record])
        if error:
            flash(error, "error")
        else:
            if record:
                values["id"] = record["id"]
                records[records.index(record)] = values
            else:
                add_id(records, values)
            save(page, records)
            flash("Saved successfully.", "success")
            return redirect(url_for("modules.listing", page=page))

    return render_template("record_form.html", page=page, title=title, fields=fields,
                           values=values, names=people(), editing=record is not None)


@modules_bp.route("/s/<page>/<int:record_id>/delete", methods=["POST"])
def delete(page, record_id):
    get_page(page)
    save(page, [r for r in load(page) if r["id"] != record_id])
    flash("Deleted successfully.", "success")
    return redirect(url_for("modules.listing", page=page))


@modules_bp.route("/class-attendance", methods=["GET", "POST"])
def class_attendance():
    """Mark a whole class at once."""
    values = request.values
    class_name = values.get("class_name", "")
    section = values.get("section", "")
    day = values.get("date") or date.today().isoformat()
    students = [s for s in load_students()
                if s.get("class_name") == class_name and s.get("section") == section]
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
                add_id(records, {"student": key, "date": day, "status": status, "remarks": ""})
        save("attendance", records)
        flash("Class attendance saved.", "success")
        return redirect(url_for("modules.listing", page="attendance"))

    return render_template("class_attendance.html", students=students, marked=marked, day=day,
                           class_name=class_name, section=section,
                           classes=CLASSES, sections=SECTIONS)
