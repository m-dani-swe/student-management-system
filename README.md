# Student Management System

A school management web app built with Python and Flask. Data is stored in JSON files.

## Screenshots
### Login
![Login page](Screenshots/login.png)

### Dashboard
![Dashboard](Screenshots/dashboard.png)

## Features

* Login with password hashing, picture CAPTCHA, CSRF protection and lockout after failed attempts
* Admin, teacher and student roles, where each person only sees what they are allowed to
* Admin creates and manages user accounts; users change their own password
* Students with marks, grades, average and topper
* Teachers, library, accounts, classes, subjects, routine, attendance, exams, notices, transport and dormitory
* Add, edit, delete and search, plus whole-class attendance
* IDs of deleted records are never reused

## Run it

```
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. On the first run you create your own admin account.
The admin then creates logins for teachers and students under **User Accounts**.

## Project layout

|File|Purpose|
|-|-|
|`app.py`|Starts the app; dashboard and student pages|
|`auth.py`, `captcha.py`|Login, passwords and CAPTCHA|
|`access.py`|Who may see and change what|
|`users.py`|Admin page for user accounts|
|`teachers.py`, `modules.py`|Teacher pages and the other sections|
|`sections.py`|Fields for each section|
|`students.py`, `records.py`, `photos.py`, `ids.py`|Data and file handling|
|`templates/`, `static/`|Pages and styles|

## Limitations

This is a learning project, not production software.

* JSON storage is not safe for many users at once
* Teachers see students by class, not by section
* No e-mail password reset; the admin resets passwords
* Needs HTTPS and a production server before going online
