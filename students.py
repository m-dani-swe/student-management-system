"""Student data: saving, loading and grading."""

from db import delete, insert, one, rows, run, update


def load_students():
    return rows("SELECT * FROM students ORDER BY id")


def get_student(student_id):
    return one("SELECT * FROM students WHERE id=?", (student_id,))


def add_student(record):
    return insert("students", record)


def change_student(student_id, record):
    update("students", student_id, record)


def set_marks(student_id, marks):
    run("UPDATE students SET marks=? WHERE id=?", (marks, student_id))


def remove_student(student_id):
    delete("students", student_id)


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


def roll_key(student):
    """Sort by roll number (1, 2, 10 ...) and then by name."""
    roll = str(student.get("roll") or "")
    return (0, int(roll), student["name"].lower()) if roll.isdecimal() else (1, 0, student["name"].lower())
