"""Saving, loading and checking the records of every section."""

import math

from db import delete, get_db, insert, one, q, rows, update
from sections import PAGES
from students import load_students
from teachers import load_teachers


def load(page):
    assert page in PAGES
    return rows(f"SELECT * FROM {q(page)} ORDER BY id")


def get_record(page, record_id):
    assert page in PAGES
    return one(f"SELECT * FROM {q(page)} WHERE id=?", (record_id,))


def add_record(page, values):
    return insert(page, values)


def change_record(page, record_id, values):
    update(page, record_id, values)


def delete_record(page, record_id):
    assert page in PAGES
    delete(page, record_id)


def mark_attendance(day, statuses):
    """Save {student id: status} for one date. All of it is saved, or none of it."""
    with get_db() as conn:
        for student, status in statuses.items():
            changed = conn.execute('UPDATE attendance SET status=? WHERE student=? AND date=?',
                                   (status, student, day)).rowcount
            if not changed:
                conn.execute('INSERT INTO attendance (student, date, status, remarks) VALUES (?,?,?,?)',
                             (student, day, status, ""))


def attendance_stats(records):
    """Counts and a percentage for a list of attendance rows. Late counts as attended."""
    counts = {status: sum(r["status"] == status for r in records)
              for status in ("Present", "Absent", "Late", "Leave")}
    days = len(records)
    attended = counts["Present"] + counts["Late"]
    return {**counts, "days": days, "percent": round(attended * 100 / days) if days else None}


def people():
    """Names for the Student and Teacher drop-downs, as {id: name}."""
    teachers = {}
    for t in load_teachers():
        name = f"{t['first_name']} {t['last_name']}".strip()
        teachers[str(t["id"])] = name or f"Teacher {t['id']}"
    return {"student": {str(s["id"]): s["name"] for s in load_students()},
            "teacher": teachers}


def overlaps(a, b):
    return a["start"] < b["end"] and b["start"] < a["end"]


def check(page, fields, record, others):
    """Return an error message, or None if the record is fine."""
    for field in fields:
        value = record[field["name"]]
        label = field["label"]
        if field["required"] and not value:
            return f"{label} is required."
        if value and field["type"] == "number":
            try:
                number = float(value)
            except ValueError:
                return f"{label} must be a number."
            if not math.isfinite(number) or number < 0:
                return f"{label} must be 0 or more."

    # The second date or time cannot be before the first
    for first, second in [("issue_date", "due_date"), ("issue_date", "return_date"),
                          ("check_in", "check_out"), ("date", "expiry")]:
        if record.get(first) and record.get(second) and record[second] < record[first]:
            return "The end date cannot be before the start date."
    if record.get("start") and record.get("end") and record["end"] <= record["start"]:
        return "End time must be after start time."

    if page == "results" and float(record["obtained"]) > float(record["total"]):
        return "Marks obtained cannot be more than total marks."
    if page == "subjects" and record["pass_marks"] and record["full_marks"]:
        if float(record["pass_marks"]) > float(record["full_marks"]):
            return "Pass marks cannot be more than full marks."

    for other in others:
        if page == "attendance" and (other["student"], other["date"]) == (record["student"], record["date"]):
            return "Attendance for this student is already marked on that date."
        if page == "classes" and (other["class_name"], other["section"]) == (record["class_name"], record["section"]):
            return "This class and section already exists."
        if page == "routine" and other["day"] == record["day"] and overlaps(other, record):
            if (other["class_name"], other["section"]) == (record["class_name"], record["section"]):
                return "This class already has a lesson at that time."
            if record["teacher"] and other["teacher"] == record["teacher"]:
                return "This teacher is already busy at that time."
    return None
