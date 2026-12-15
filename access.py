"""Who may see and change what. Anything not listed here is blocked."""

from functools import wraps

from flask import abort, g

from records import load
from students import load_students

# What each non-admin role may do on each section: r = view, w = add/edit, d = delete
PERMS = {
    "teacher": {"attendance": "rw", "results": "rw", "routine": "r", "exams": "r",
                "subjects": "r", "classes": "r", "notices": "r"},
    "student": {"attendance": "r", "results": "r", "issues": "r", "riders": "r",
                "dormitory": "r", "account": "r", "routine": "r", "exams": "r",
                "subjects": "r", "classes": "r", "notices": "r", "books": "r", "routes": "r"},
}
STUDENT_OWN = ("attendance", "results", "issues", "riders", "dormitory", "account")


def role():
    return g.user["role"] if g.get("user") else None


def require(*roles):
    """Put under @app.route to limit a page to certain roles."""
    def wrap(view):
        @wraps(view)
        def inner(*args, **kwargs):
            if role() not in roles:
                abort(403)
            return view(*args, **kwargs)
        return inner
    return wrap


def page_access(page):
    if role() == "admin":
        return "rwd"
    return PERMS.get(role(), {}).get(page, "")


def _cached(key, make):
    store = g.setdefault("_access_cache", {})
    if key not in store:
        store[key] = make()
    return store[key]


def my_student():
    link = g.user["link"]
    return next((s for s in load_students() if s["id"] == link), None)


def teacher_scope():
    """(class, section) pairs from Class and Routine, plus whole classes from Subject."""
    def make():
        me = str(g.user["link"])
        pairs = {(r["class_name"], r["section"]) for page in ("classes", "routine")
                 for r in load(page) if r.get("teacher") == me}
        whole = {r["class_name"] for r in load("subjects") if r.get("teacher") == me}
        return pairs, whole
    return _cached("scope", make)


def teacher_classes():
    pairs, whole = teacher_scope()
    return {c for c, _ in pairs} | whole


def student_in_scope(student):
    if role() == "admin":
        return True
    if role() == "student":
        return student["id"] == g.user["link"]
    if role() == "teacher":
        pairs, whole = teacher_scope()
        return (student.get("class_name"), student.get("section")) in pairs \
            or student.get("class_name") in whole
    return False


def students_in_scope():
    return _cached("students", lambda: [s for s in load_students() if student_in_scope(s)])


def record_visible(page, record):
    """True if the current user may see this record of a section."""
    if role() == "admin":
        return True

    if role() == "teacher":
        if page in ("attendance", "results"):
            return str(record.get("student")) in {str(s["id"]) for s in students_in_scope()}
        if page == "routine":
            return record.get("teacher") == str(g.user["link"])
        if page in ("exams", "subjects", "classes"):
            return record.get("class_name") in teacher_classes()
        if page == "notices":
            return record.get("audience") in ("Everyone", "Teachers")
        return False

    if role() == "student":
        me = str(g.user["link"])
        mine = my_student()
        if page in STUDENT_OWN:
            return record.get("student") == me
        if page in ("routine", "classes"):
            return bool(mine) and (record.get("class_name"), record.get("section")) == \
                (mine.get("class_name"), mine.get("section"))
        if page in ("exams", "subjects"):
            return bool(mine) and record.get("class_name") == mine.get("class_name")
        if page == "notices":
            return record.get("audience") in ("Everyone", "Students")
        if page == "books":
            return True
        if page == "routes":
            return record.get("route") in {r.get("route") for r in load("riders")
                                           if r.get("student") == me}
    return False
