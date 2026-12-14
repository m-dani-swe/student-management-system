"""Student data: saving, loading, searching and grading."""

import json
import os

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "students.json")


# ---------- Data ----------

def load_students():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_students(students):
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(students, file, indent=4)


def find_student(students, student_id):
    for student in students:
        if student["id"] == student_id:
            return student
    return None


def get_grade(marks):
    if marks >= 90:
        return "A+"
    elif marks >= 80:
        return "A"
    elif marks >= 70:
        return "B"
    elif marks >= 60:
        return "C"
    elif marks >= 50:
        return "D"
    return "F"


def parse_marks(text):
    """Return marks as a number from 0 to 100, or None if invalid."""
    try:
        marks = float(text)
    except ValueError:
        return None
    return marks if 0 <= marks <= 100 else None


def next_id(students):
    """Used when the Admission ID box is left empty."""
    return max((s["id"] for s in students), default=0) + 1
