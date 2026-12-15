"""Teacher section: data and web routes. Every field is optional."""

import json
import os

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from auth import remove_accounts
from ids import mark_used, next_free
from photos import is_allowed, remove_photo, save_photo

teachers_bp = Blueprint("teachers", __name__, url_prefix="/teachers")

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "teachers.json")
FIELDS = ["first_name", "last_name", "gender", "dob", "subject", "qualification",
          "class_name", "joining_date", "email", "phone", "address", "bio"]


@teachers_bp.before_request
def admin_only():
    if g.user["role"] != "admin":
        abort(403)


def load_teachers():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_teachers(teachers):
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(teachers, file, indent=4)


def find_teacher(teachers, teacher_id):
    return next((t for t in teachers if t["id"] == teacher_id), None)


@teachers_bp.route("/")
def teacher_list():
    teachers = load_teachers()
    search = request.args.get("search", "").strip()
    if search:
        word = search.lower()
        teachers = [t for t in teachers
                    if search == str(t["id"])
                    or word in f"{t['first_name']} {t['last_name']} {t['subject']}".lower()]
    return render_template("teachers.html", teachers=teachers, search=search)


@teachers_bp.route("/add", methods=["GET", "POST"])
@teachers_bp.route("/<int:teacher_id>/edit", methods=["GET", "POST"])
def teacher_form(teacher_id=None):
    teachers = load_teachers()
    teacher = None
    if teacher_id is not None:
        teacher = find_teacher(teachers, teacher_id)
        if not teacher:
            abort(404)

    values = dict(teacher or {})

    if request.method == "POST":
        values = {field: request.form.get(field, "").strip() for field in FIELDS}
        photo = request.files.get("photo")
        has_photo = bool(photo and photo.filename)

        if not any(values.values()) and not has_photo:
            flash("Fill in at least one field before saving.", "error")
        elif has_photo and not is_allowed(photo.filename):
            flash("The photo must be a PNG or JPG file.", "error")
        else:
            values["id"] = teacher["id"] if teacher else next_free("teachers", [t["id"] for t in teachers])
            values["photo"] = (teacher or {}).get("photo", "")
            if has_photo:
                remove_photo(values["photo"])
                values["photo"] = save_photo(photo)

            if teacher:
                teachers[teachers.index(teacher)] = values
            else:
                teachers.append(values)
            save_teachers(teachers)
            flash("Teacher saved successfully.", "success")
            return redirect(url_for("teachers.teacher_list"))

    return render_template("teacher_form.html", values=values, editing=teacher is not None)


@teachers_bp.route("/<int:teacher_id>/delete", methods=["POST"])
def delete_teacher(teacher_id):
    teachers = load_teachers()
    teacher = find_teacher(teachers, teacher_id)
    if teacher:
        teachers.remove(teacher)
        save_teachers(teachers)
        remove_photo(teacher.get("photo"))
        mark_used("teachers", teacher_id)
        remove_accounts("teacher", teacher_id)
        flash("Teacher deleted successfully.", "success")
    else:
        flash("Teacher not found.", "error")
    return redirect(url_for("teachers.teacher_list"))
