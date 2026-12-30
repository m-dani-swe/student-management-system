# Student Management System

A school management web app for Class KG to 10th Grade, built with Python and Flask. It runs on a normal Windows computer, keeps its data in a local SQLite database, and can be shared with other computers on the school network.

![Dashboard](Screenshots/dashboard.png)

## What it does

**Three kinds of login, and everyone sees only what they should**
- **Admin** can do everything: students, teachers, accounts, promotion, backups.
- **Teachers** see their own classes, take attendance, and enter results.
- **Students** see only their own attendance, results and class information.

Anything that isn't specifically allowed is blocked.

**For teachers**
- Take attendance for a whole class on one page: tap Present, Absent, Late or Leave for each student, or use **All Present** / **All Absent** and change the exceptions.
- Monthly attendance report with a warning for students under 75%, and CSV download.

**For the office**
- Students from KG to 10th, with filters, search, pagination and CSV export.
- Printable report cards.
- Year-end promotion: moves every class up one grade in a single step (10th becomes Alumni).
- One-click database backup.
- Teachers, library, accounts, classes, subjects, routine, exams and results, notices, transport and dormitory.

**Logins and security**
- Passwords are stored as hashes, never as plain text.
- Picture CAPTCHA, CSRF protection, and a short lockout after repeated wrong passwords.
- Accounts created by the admin must choose their own password at first login.
- Forgotten password? Users get a one-time reset link by email (valid for 30 minutes).

## Screenshots

| Take attendance | Report card |
|---|---|
| ![Take attendance](Screenshots/take-attendance.png) | ![Report card](Screenshots/report-card.png) |

| Students | Attendance report |
|---|---|
| ![Students](Screenshots/students.png) | ![Attendance report](Screenshots/attendance-report.png) |

| Login | Forgot password |
|---|---|
| ![Login](Screenshots/login.png) | ![Forgot password](Screenshots/forgot-password.png) |

The screenshots use made-up demo names.

## Run it on your own computer

You need Python 3 installed.

```
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. On the first run you create your own admin account. There is no default password.

On Windows, `create_shortcut.ps1` puts a **Student Management** icon on your Desktop that starts the app and opens the page:

```
powershell -ExecutionPolicy Bypass -File .\create_shortcut.ps1
```

## Share it with the whole school

One computer in the school runs the app, and everyone else opens it in their browser over the school Wi-Fi or network.

```
python serve_network.py
```

(or double-click the **Student Management (Network)** shortcut). The window prints the address other computers should use, for example `http://192.168.1.20:5000`.

Things to know:
- The first time, Windows Firewall asks whether to allow Python. Allow it on **Private** networks only.
- Keep that computer switched on and awake while people are using the app.
- Ask whoever manages the router to give that computer a fixed IP address, so the address doesn't change.
- The data lives in `school.db` on that computer. Use **Backup** often and keep copies somewhere else.

## Password reset emails

Copy `mail_config.example.json` to `mail_config.json` and fill in your mail account. For Gmail, turn on 2-Step Verification and create an **App password** to use here, not your normal password.

```json
{
  "host": "smtp.gmail.com",
  "port": 587,
  "security": "starttls",
  "username": "yourschool@gmail.com",
  "password": "your-app-password",
  "sender": "School Name <yourschool@gmail.com>",
  "base_url": "http://192.168.1.20:5000"
}
```

`base_url` is the address people use to open the app. It goes into the reset links. `mail_config.json` is listed in `.gitignore`, so it is never uploaded.

Until email is set up, reset messages are printed in the server window instead of being sent, which is handy for testing.

## Files

| File | What it does |
|---|---|
| `app.py` | Starts the app; dashboards and the student pages |
| `auth.py`, `captcha.py`, `mailer.py` | Login, CAPTCHA, password reset and email |
| `access.py` | Who is allowed to see and do what |
| `db.py` | SQLite database, and a one-time import of older JSON data |
| `students.py`, `teachers.py`, `users.py` | Students, teachers and login accounts |
| `modules.py`, `records.py`, `sections.py` | Attendance and all the other sections |
| `reports.py` | Report cards, attendance report, CSV, promotion, backup |
| `serve_network.py` | Runs the app for the school network |
| `templates/`, `static/` | Pages, styles and images |

## Before using real student data

This started as a learning project, and it has had a lot of testing, but it hasn't had an outside security review.
- Fine for a school network. If you put it on the internet, you need HTTPS and a proper host, and someone experienced should review it first.
- Check what your local rules say about keeping children's data.
- Teachers are limited by class, not by section.
- Back up `school.db` regularly. It is not uploaded to GitHub on purpose.
