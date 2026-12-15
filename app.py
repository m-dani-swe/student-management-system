"""Student Management System - Flask routes."""

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

from access import (my_student, page_access, record_visible, require, role,
                    student_in_scope, students_in_scope, teacher_classes)
from auth import auth_bp, csrf_token, remove_accounts, secret_key
from ids import mark_used, next_free, was_used
from modules import modules_bp
from photos import is_allowed, remove_photo, save_photo
from records import load
from sections import MENU, PAGES
from students import find_student, get_grade, load_students, parse_marks, save_students
from teachers import load_teachers, teachers_bp
from users import users_bp

app = Flask(__name__)
app.secret_key = secret_key()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # photos up to 2 MB
app.jinja_env.globals["csrf_token"] = csrf_token
for blueprint in (auth_bp, teachers_bp, users_bp, modules_bp):
    app.register_blueprint(blueprint)

# Change these lists to edit the drop-downs
OPTIONS = {
    "gender": ["Female", "Male", "Other"],
    "blood_group": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
    "class_name": [str(n) for n in range(1, 13)],
    "section": ["A", "B", "C", "D"],
}
REQUIRED = ["first_name", "last_name", "gender", "dob", "blood_group",
            "religion", "class_name", "section"]
FIELDS = REQUIRED + ["roll", "email", "phone", "bio"]


def build_nav():
    """The sidebar. Each person only gets links to pages they may open."""
    def entry(label, *links):
        opened = any(request.path.rstrip("/").startswith(url.rstrip("/")) for _, url in links if url != "/")
        return {"label": label, "links": list(links), "open": opened}

    nav = [entry("Dashboard", ("Dashboard", url_for("dashboard")))]
    if role() == "admin":
        nav.append(entry("Students", ("All Students", url_for("student_list")),
                         ("+ Add Student", url_for("student_form"))))
        nav.append(entry("Teachers", ("All Teachers", url_for("teachers.teacher_list")),
                         ("+ Add Teacher", url_for("teachers.teacher_form"))))
        nav.append(entry("User Accounts", ("User Accounts", url_for("users.listing"))))
    elif role() == "teacher":
        nav.append(entry("My Students", ("My Students", url_for("student_list"))))

    for label, first, second in MENU:
        links = [(PAGES[p][0], url_for("modules.listing", page=p))
                 for p in (first, second) if p and "r" in page_access(p)]
        if first == "attendance" and "w" in page_access("attendance"):
            links.append(("Mark Whole Class", url_for("modules.class_attendance")))
        if links:
            nav.append(entry(label, *links))
    return nav


@app.context_processor
def shared_values():
    if not g.get("user"):
        return {}
    return {"nav": build_nav(), "role": role(), "get_grade": get_grade}


@app.errorhandler(403)
def forbidden(error):
    return render_template("forbidden.html"), 403


# ---------- Dashboard ----------

@app.route("/")
def dashboard():
    if role() == "student":
        me = my_student()
        attendance = [r for r in load("attendance") if r["student"] == str(g.user["link"])]
        counts = {s: sum(r["status"] == s for r in attendance) for s in ("Present", "Absent", "Late", "Leave")}
        percent = f"{counts['Present'] * 100 / len(attendance):.0f}%" if attendance else "-"
        return render_template("dashboard.html", me=me, counts=counts, percent=percent,
                               days=len(attendance))

    students = load_students() if role() == "admin" else students_in_scope()
    average, toppers = "-", "-"
    if students:
        average = f"{sum(s['marks'] for s in students) / len(students):.2f}"
        highest = max(s["marks"] for s in students)
        toppers = ", ".join(s["name"] for s in students if s["marks"] == highest)
    classes = ", ".join(sorted(teacher_classes())) or "-" if role() == "teacher" else ""
    return render_template("dashboard.html", total=len(students), average=average, toppers=toppers,
                           teacher_total=len(load_teachers()) if role() == "admin" else 0,
                           classes=classes)


# ---------- Students ----------

@app.route("/students")
@require("admin", "teacher")
def student_list():
    students = load_students() if role() == "admin" else students_in_scope()
    query = request.args.get("q", "").strip()
    if query:
        students = [s for s in students
                    if query == str(s["id"]) or query.lower() in s["name"].lower()]
    if request.args.get("sort") == "marks":
        students = sorted(students, key=lambda s: s["marks"], reverse=True)
    return render_template("students.html", students=students, query=query)


@app.route("/students/add", methods=["GET", "POST"])
@app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@require("admin")
def student_form(student_id=None):
    students = load_students()
    student = None
    if student_id is not None:
        student = find_student(students, student_id)
        if not student:
            abort(404)

    values = dict(student or {})
    # Records made by the older app only have a full name
    if student and "first_name" not in values:
        first, _, last = student["name"].partition(" ")
        values.update(first_name=first, last_name=last)

    if request.method == "POST":
        values = {field: request.form.get(field, "").strip() for field in FIELDS}
        values["marks"] = request.form.get("marks", "").strip()
        values["id"] = student["id"] if student else request.form.get("id", "").strip()
        marks = parse_marks(values["marks"])
        photo = request.files.get("photo")

        chosen = None  # an Admission ID typed by the admin
        if not student and values["id"]:
            chosen = int(values["id"]) if values["id"].isdecimal() and int(values["id"]) > 0 else False

        error = None
        if any(not values[field] for field in REQUIRED):
            error = "Please fill in all fields marked *."
        elif marks is None:
            error = "Marks must be between 0 and 100."
        elif chosen is False:
            error = "Admission ID must be a positive number."
        elif chosen and find_student(students, chosen):
            error = "A student with this Admission ID already exists."
        elif chosen and was_used("students", chosen):
            error = "This Admission ID belonged to a deleted student and cannot be reused."
        elif photo and photo.filename and not is_allowed(photo.filename):
            error = "The photo must be a PNG or JPG file."

        if error:
            flash(error, "error")
        else:
            if student:
                new_id = student["id"]
            elif chosen:
                new_id = chosen
                mark_used("students", chosen)
            else:
                new_id = next_free("students", [s["id"] for s in students])
            record = {field: values[field] for field in FIELDS}
            record["id"] = new_id
            record["name"] = f"{values['first_name']} {values['last_name']}".strip()
            record["marks"] = marks
            record["photo"] = (student or {}).get("photo", "")
            if photo and photo.filename:
                remove_photo(record["photo"])
                record["photo"] = save_photo(photo)

            if student:
                students[students.index(student)] = record
            else:
                students.append(record)
            save_students(students)
            flash("Student saved successfully.", "success")
            return redirect(url_for("student_list"))

    return render_template("form.html", values=values, editing=student is not None, options=OPTIONS)


@app.route("/students/<int:student_id>/marks", methods=["POST"])
@require("admin", "teacher")
def update_marks(student_id):
    """Teachers can change the marks of their own students only."""
    students = load_students()
    student = find_student(students, student_id)
    if not student or not student_in_scope(student):
        abort(403)
    marks = parse_marks(request.form.get("marks", ""))
    if marks is None:
        flash("Marks must be between 0 and 100.", "error")
    else:
        student["marks"] = marks
        save_students(students)
        flash(f"Marks updated for {student['name']}.", "success")
    return redirect(url_for("student_list"))


@app.route("/students/<int:student_id>/delete", methods=["POST"])
@require("admin")
def delete_student(student_id):
    students = load_students()
    student = find_student(students, student_id)
    if student:
        students.remove(student)
        save_students(students)
        remove_photo(student.get("photo"))
        mark_used("students", student_id)
        remove_accounts("student", student_id)
        flash("Student deleted successfully.", "success")
    else:
        flash("Student not found.", "error")
    return redirect(url_for("student_list"))


if __name__ == "__main__":
    app.run(debug=False)
