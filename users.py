"""Admin page for creating and managing login accounts."""

import re

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from auth import ROLES, load_users, make_account, save_users
from students import load_students
from teachers import load_teachers

users_bp = Blueprint("users", __name__, url_prefix="/users")


@users_bp.before_request
def admin_only():
    if g.user["role"] != "admin":
        abort(403)


def people():
    students = {s["id"]: s["name"] for s in load_students()}
    teachers = {t["id"]: f"{t['first_name']} {t['last_name']}".strip() or f"Teacher {t['id']}"
                for t in load_teachers()}
    return students, teachers


@users_bp.route("/")
def listing():
    students, teachers = people()
    rows = []
    for name, account in load_users().items():
        person = {"student": students, "teacher": teachers}.get(account["role"], {}).get(account["link"])
        rows.append({"name": name, "role": account["role"],
                     "person": f"{person} (ID {account['link']})" if person else "-"})
    return render_template("users.html", rows=rows)


@users_bp.route("/add", methods=["GET", "POST"])
def add():
    users = load_users()
    students, teachers = people()
    values = {}
    if request.method == "POST":
        values = {k: request.form.get(k, "").strip() for k in ("username", "role", "student", "teacher")}
        password = request.form.get("password", "")
        role = values["role"]
        link = None
        if role in ("student", "teacher"):
            raw = values[role]
            link = int(raw) if raw.isdecimal() else None

        if not re.fullmatch(r"[A-Za-z0-9_.@-]{3,50}", values["username"]):
            error = "Username: 3-50 letters, numbers or . _ @ - (no spaces)."
        elif values["username"].lower() in (n.lower() for n in users):
            error = "That username is already taken."
        elif len(password) < 8:
            error = "Password needs 8+ characters."
        elif role not in ROLES:
            error = "Choose a role."
        elif role != "admin" and link not in {"student": students, "teacher": teachers}[role]:
            error = f"Choose which {role} this account belongs to."
        elif role != "admin" and any(u["role"] == role and u["link"] == link for u in users.values()):
            error = f"That {role} already has an account."
        else:
            users[values["username"]] = make_account(password, role, link, must_change=True)
            save_users(users)
            flash("Account created. The user must choose a new password at first login.", "success")
            return redirect(url_for("users.listing"))
        flash(error, "error")
    return render_template("user_form.html", values=values, students=students, teachers=teachers)


@users_bp.route("/reset", methods=["POST"])
def reset():
    users = load_users()
    name = request.form.get("username", "")
    password = request.form.get("password", "")
    if name not in users:
        flash("Account not found.", "error")
    elif len(password) < 8:
        flash("Password needs 8+ characters.", "error")
    else:
        users[name]["hash"] = generate_password_hash(password)
        users[name]["must_change"] = name != g.user["name"]
        save_users(users)
        flash(f"Password for {name} was reset.", "success")
    return redirect(url_for("users.listing"))


@users_bp.route("/delete", methods=["POST"])
def delete():
    users = load_users()
    name = request.form.get("username", "")
    if name not in users:
        flash("Account not found.", "error")
    elif name == g.user["name"]:
        flash("You cannot delete your own account.", "error")
    elif users[name]["role"] == "admin" and sum(u["role"] == "admin" for u in users.values()) == 1:
        flash("You cannot delete the last admin.", "error")
    else:
        del users[name]
        save_users(users)
        flash("Account deleted.", "success")
    return redirect(url_for("users.listing"))
