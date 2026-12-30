"""Login, accounts, roles and protection of every page."""

import hashlib
import os
import re
import secrets
import time

from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db, one, rows, run
import mailer
from captcha import check_captcha, draw_captcha, new_captcha

auth_bp = Blueprint("auth", __name__)

BASE = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(BASE, "secret.key")
ROLES = ["admin", "teacher", "student"]

MAX_TRIES = 5
LOCK_SECONDS = 60
failures = {}  # visitor address -> (number of failures, time of last one)

RESET_MINUTES = 30
RESET_PER_ACCOUNT = 3   # reset e-mails per account per hour
RESET_PER_VISITOR = 10  # reset requests per visitor per hour
reset_log = {}          # account name or visitor address -> times of recent requests
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def secret_key():
    """A random key, created once and kept in secret.key."""
    if not os.path.exists(KEY_FILE):
        with open(KEY_FILE, "w", encoding="utf-8") as file:
            file.write(secrets.token_hex(32))
    with open(KEY_FILE, "r", encoding="utf-8") as file:
        return file.read().strip()


def load_users():
    """{username: {hash, role, link, must_change, email}}"""
    return {r["username"]: {"hash": r["hash"], "role": r["role"], "link": r["link"],
                            "must_change": bool(r["must_change"]), "email": r["email"]}
            for r in rows("SELECT * FROM users")}


def add_user(name, account):
    run("INSERT INTO users (username, hash, role, link, must_change, email) VALUES (?,?,?,?,?,?)",
        (name, account["hash"], account["role"], account["link"], int(account["must_change"]),
         account.get("email", "")))


def update_user(name, **changes):
    for column, value in changes.items():
        assert column in ("hash", "must_change", "email")
        run(f"UPDATE users SET {column}=? WHERE username=?", (int(value) if column == "must_change" else value, name))


def make_account(password, role, link=None, must_change=False, email=""):
    return {"hash": generate_password_hash(password), "role": role, "link": link,
            "must_change": must_change, "email": email}


def valid_email(text):
    return len(text) <= 254 and bool(EMAIL_PATTERN.fullmatch(text))


def email_owner(email):
    """The account that uses this address (not case sensitive), or None."""
    row = one("SELECT username FROM users WHERE lower(email)=lower(?)", (email,))
    return row["username"] if row else None


def check_new_email(email, own_name=None):
    """Return an error message, or None if the address can be saved."""
    if not valid_email(email):
        return "That e-mail address does not look right."
    owner = email_owner(email)
    if owner and owner != own_name:
        return "Another account already uses that e-mail address."
    return None


def remove_accounts(role, link):
    """Delete the login of a student or teacher who has been deleted."""
    run("DELETE FROM users WHERE role=? AND link=?", (role, link))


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
                  "must_change": account["must_change"], "email": account["email"]}
    elif name:
        session.clear()

    static = request.endpoint == "static"
    public = request.endpoint in ("auth.login", "auth.setup", "auth.forgot", "auth.reset",
                                        "auth.captcha_image") or (
        static and request.view_args.get("filename") in ("style.css", "login.css", "favicon.png", "logo.png"))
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
            add_user(username, make_account(password, "admin"))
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
            update_user(g.user["name"], hash=generate_password_hash(new), must_change=False)
            flash("Password changed.", "success")
            return redirect(url_for("dashboard"))
    return render_template("password.html", forced=g.user["must_change"])


@auth_bp.route("/email", methods=["POST"])
def change_email():
    """Save or remove your own e-mail address (needs your password)."""
    account = load_users()[g.user["name"]]
    email = request.form.get("email", "").strip()
    if not check_password_hash(account["hash"], request.form.get("current", "")):
        flash("Your password is wrong, so the e-mail was not changed.", "error")
    elif email and check_new_email(email, g.user["name"]):
        flash(check_new_email(email, g.user["name"]), "error")
    else:
        update_user(g.user["name"], email=email)
        flash("E-mail saved." if email else "E-mail removed.", "success")
    return redirect(url_for("auth.password"))


def too_many(key, limit):
    """Count this request and say whether the hourly limit is already used up."""
    now = time.time()
    recent = [t for t in reset_log.get(key, []) if now - t < 3600]
    reset_log[key] = recent + [now]
    return len(recent) >= limit


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def reset_link(username):
    """Make a one-time link. Only a hash of it is stored."""
    token = secrets.token_urlsafe(32)
    run("DELETE FROM reset_tokens WHERE username=? OR expires<?", (username, time.time()))
    run("INSERT INTO reset_tokens VALUES (?,?,?)",
        (hash_token(token), username, time.time() + RESET_MINUTES * 60))
    base = mailer.load_config().get("base_url") or request.host_url
    return base.rstrip("/") + url_for("auth.reset", token=token)


def token_owner(token):
    row = one("SELECT username, expires FROM reset_tokens WHERE token_hash=?", (hash_token(token),))
    if row and row["expires"] > time.time():
        return row["username"]
    return None


@auth_bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        who = request.form.get("who", "").strip()
        if not check_captcha(request.form.get("token", ""), request.form.get("captcha", "")):
            flash("Wrong CAPTCHA. Try the new one.", "error")
        else:
            blocked = too_many("visitor:" + str(request.remote_addr), RESET_PER_VISITOR)
            users = load_users()
            name = who if who in users else email_owner(who) if "@" in who else None
            if name and users[name]["email"] and not blocked and not too_many("account:" + name, RESET_PER_ACCOUNT):
                link = reset_link(name)
                mailer.send_mail(
                    users[name]["email"], "Reset your password",
                    f"Hello {name},\n\nSomeone asked to reset the password for your account.\n"
                    f"Open this link to choose a new one. It works once and expires in {RESET_MINUTES} minutes:\n\n"
                    f"{link}\n\nIf this was not you, ignore this message. Your password stays the same.\n")
            # The same answer every time, so nobody can use this page to find out who has an account
            flash("If that account has an e-mail address saved, we have sent a reset link to it. "
                  "Check your inbox and spam folder.", "success")
            return redirect(url_for("auth.login"))
    return render_template("login.html", page="forgot", token=new_captcha())


@auth_bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    name = token_owner(token)
    if name is None:
        flash("This link has expired or was already used. Request a new one.", "error")
        return redirect(url_for("auth.forgot"))

    if request.method == "POST":
        new = request.form.get("new", "")
        if len(new) < 8:
            flash("The new password needs 8+ characters.", "error")
        elif new != request.form.get("confirm", ""):
            flash("The passwords do not match.", "error")
        else:
            update_user(name, hash=generate_password_hash(new), must_change=False)
            run("DELETE FROM reset_tokens WHERE username=?", (name,))
            account = load_users()[name]
            if account["email"]:
                mailer.send_mail(account["email"], "Your password was changed",
                                 f"Hello {name},\n\nThe password for your account was just changed. "
                                 "If this was not you, tell your administrator straight away.\n")
            flash("Password changed. You can log in now.", "success")
            return redirect(url_for("auth.login"))

    # Keep the secret link out of Referer headers and out of the browser cache
    return (render_template("login.html", page="reset", name=name), 200,
            {"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
