"""Student Management System - Flask routes."""


from flask import Flask, abort, flash, redirect, render_template, request, url_for

from auth import auth_bp, csrf_token, secret_key
from modules import modules_bp
from photos import is_allowed, remove_photo, save_photo
from sections import MENU, PAGES
from students import (find_student, get_grade, load_students, next_id, parse_marks,
                      save_students)
from teachers import load_teachers, teachers_bp

app = Flask(__name__)
app.secret_key = secret_key()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.jinja_env.globals["csrf_token"] = csrf_token
app.register_blueprint(auth_bp)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # photos up to 2 MB
app.register_blueprint(teachers_bp)
app.register_blueprint(modules_bp)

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

@app.context_processor
def shared_values():
    return {"menu": MENU, "pages": PAGES, "get_grade": get_grade}


# ---------- Routes ----------

@app.route("/")
def dashboard():
    students = load_students()
    average, toppers = "-", "-"
    if students:
        average = f"{sum(s['marks'] for s in students) / len(students):.2f}"
        highest = max(s["marks"] for s in students)
        toppers = ", ".join(s["name"] for s in students if s["marks"] == highest)
    return render_template("dashboard.html", total=len(students), average=average, toppers=toppers,
                           teacher_total=len(load_teachers()))


@app.route("/students")
def student_list():
    students = load_students()
    query = request.args.get("q", "").strip()
    if query:
        students = [s for s in students
                    if query == str(s["id"]) or query.lower() in s["name"].lower()]
    if request.args.get("sort") == "marks":
        students = sorted(students, key=lambda s: s["marks"], reverse=True)
    return render_template("students.html", students=students, query=query)


@app.route("/students/add", methods=["GET", "POST"])
@app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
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

        new_id = student_id
        if not student:
            if values["id"] == "":
                new_id = next_id(students)
            elif values["id"].isdecimal() and int(values["id"]) > 0:
                new_id = int(values["id"])

        error = None
        if any(not values[field] for field in REQUIRED):
            error = "Please fill in all fields marked *."
        elif marks is None:
            error = "Marks must be between 0 and 100."
        elif new_id is None:
            error = "Admission ID must be a positive number."
        elif not student and find_student(students, new_id):
            error = "A student with this Admission ID already exists."
        elif photo and photo.filename and not is_allowed(photo.filename):
            error = "The photo must be a PNG or JPG file."

        if error:
            flash(error, "error")
        else:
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


@app.route("/students/<int:student_id>/delete", methods=["POST"])
def delete_student(student_id):
    students = load_students()
    student = find_student(students, student_id)
    if student:
        students.remove(student)
        save_students(students)
        remove_photo(student.get("photo"))
        flash("Student deleted successfully.", "success")
    else:
        flash("Student not found.", "error")
    return redirect(url_for("student_list"))


if __name__ == "__main__":
    app.run(debug=False)
