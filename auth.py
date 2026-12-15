"""Login, accounts, roles and protection of every page."""

import json
import os
import secrets
import time

from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from captcha import check_captcha, draw_captcha, new_captcha

auth_bp = Blueprint("auth", __name__)

BASE = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE, "users.json")
KEY_FILE = os.path.join(BASE, "secret.key")
ROLES = ["admin", "teacher", "student"]

MAX_TRIES = 5
LOCK_SECONDS = 60
failures = {}  # visitor address -> (number of failures, time of last one)


def secret_key():
    """A random key, created once and kept in secret.key."""
    if not os.path.exists(KEY_FILE):
        with open(KEY_FILE, "w", encoding="utf-8") as file:
            file.write(secrets.token_hex(32))
    with open(KEY_FILE, "r", encoding="utf-8") as file:
        return file.read().strip()


def load_users():
    """{username: {hash, role, link, must_change}}. Old files (username: hash) become admins."""
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE, "r", encoding="utf-8") as file:
        raw = json.load(file)
    users = {}
    for name, value in raw.items():
        if isinstance(value, str):
            value = {"hash": value, "role": "admin"}
        value.setdefault("role", "admin")
        value.setdefault("link", None)
        value.setdefault("must_change", False)
        users[name] = value
    return users


def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as file:
        json.dump(users, file, indent=4)


def make_account(password, role, link=None, must_change=False):
    return {"hash": generate_password_hash(password), "role": role, "link": link,
            "must_change": must_change}


def remove_accounts(role, link):
    """Delete the login of a student or teacher who has been deleted."""
    users = load_users()
    kept = {n: u for n, u in users.items() if not (u["role"] == role and u["link"] == link)}
    if len(kept) != len(users):
        save_users(kept)


def csrf_token():
    """Hidden value that stops other websites from submitting our forms."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(16)
    return session["csrf"]


@auth_bp.before_app_request
def protect():
    g.user = None
    if request.method == "POST":
        sent = request.form.get("csrf", "")
        if not sent or not secrets.compare_digest(sent.encode(), session.get("csrf", "").encode()):
            flash("The page expired. Please try again.", "error")
            return redirect(request.path)

    users = load_users()
    name = session.get("user")
    if name in users:  # role and link are read fresh on every request
        account = users[name]
        g.user = {"name": name, "role": account["role"], "link": account["link"],
                  "must_change": account["must_change"]}
    elif name:
        session.clear()

    static = request.endpoint == "static"
    public = request.endpoint in ("auth.login", "auth.setup", "auth.forgot", "auth.captcha_image") or (
        static and request.view_args.get("filename") in ("style.css", "login.css"))
    if g.user is None and not public:
        return redirect(url_for("auth.login" if users else "auth.setup"))
    if g.user and g.user["must_change"] and not static \
            and request.endpoint not in ("auth.password", "auth.logout"):
        return redirect(url_for("auth.password"))


@auth_bp.route("/captcha/<token>.png")
def captcha_image(token):
    picture = draw_captcha(token)
    if picture is None:
        abort(404)
    return picture, 200, {"Content-Type": "image/png", "Cache-Control": "no-store"}


@auth_bp.route("/setup", methods=["GET", "POST"])
def setup():
    """Runs only once, to create the first admin account."""
    if load_users():
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not check_captcha(request.form.get("token", ""), request.form.get("captcha", "")):
            flash("Wrong CAPTCHA. Try the new one.", "error")
        elif len(username) < 3 or len(password) < 8:
            flash("Username needs 3+ characters and password 8+.", "error")
        elif password != request.form.get("confirm", ""):
            flash("The passwords do not match.", "error")
        else:
            save_users({username: make_account(password, "admin")})
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))

    return render_template("login.html", page="setup", token=new_captcha())


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    users = load_users()
    if not users:
        return redirect(url_for("auth.setup"))

    if request.method == "POST":
        visitor = request.remote_addr
        count, last = failures.get(visitor, (0, 0))
        username = request.form.get("username", "").strip()

        if count >= MAX_TRIES and time.time() - last < LOCK_SECONDS:
            flash("Too many attempts. Wait one minute.", "error")
        elif not check_captcha(request.form.get("token", ""), request.form.get("captcha", "")):
            flash("Wrong CAPTCHA. Try the new one.", "error")
        elif username in users and check_password_hash(users[username]["hash"], request.form.get("password", "")):
            failures.pop(visitor, None)
            session.clear()
            session["user"] = username
            return redirect(url_for("dashboard"))
        else:
            failures[visitor] = (count + 1 if time.time() - last < LOCK_SECONDS else 1, time.time())
            flash("Wrong username or password.", "error")

    return render_template("login.html", page="login", token=new_captcha())


@auth_bp.route("/password", methods=["GET", "POST"])
def password():
    """Every user can change their own password."""
    users = load_users()
    account = users[g.user["name"]]
    if request.method == "POST":
        new = request.form.get("new", "")
        if not check_password_hash(account["hash"], request.form.get("current", "")):
            flash("Your current password is wrong.", "error")
        elif len(new) < 8:
            flash("The new password needs 8+ characters.", "error")
        elif new != request.form.get("confirm", ""):
            flash("The new passwords do not match.", "error")
        elif check_password_hash(account["hash"], new):
            flash("Choose a password different from the current one.", "error")
        else:
            account["hash"] = generate_password_hash(new)
            account["must_change"] = False
            save_users(users)
            flash("Password changed.", "success")
            return redirect(url_for("dashboard"))
    return render_template("password.html", forced=g.user["must_change"])


@auth_bp.route("/forgot")
def forgot():
    return render_template("login.html", page="forgot")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
