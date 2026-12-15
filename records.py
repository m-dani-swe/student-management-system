"""Saving, loading and checking the records of every section."""

import json
import math
import os

from ids import next_free
from students import load_students
from teachers import load_teachers

DATA_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def load(page):
    path = os.path.join(DATA_FOLDER, page + ".json")
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save(page, records):
    os.makedirs(DATA_FOLDER, exist_ok=True)
    with open(os.path.join(DATA_FOLDER, page + ".json"), "w", encoding="utf-8") as file:
        json.dump(records, file, indent=4)


def add_id(page, records, record):
    record["id"] = next_free("section_" + page, [r["id"] for r in records])
    records.append(record)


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
